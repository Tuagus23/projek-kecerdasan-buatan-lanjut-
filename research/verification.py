import re
from datetime import date, datetime, timedelta, timezone
from typing import Protocol


PLATE_PATTERN = re.compile(r"([A-Z]{1,2})([0-9]{1,4})([A-Z]{1,3})")
SYNTHETIC_RECORDS = {
    "DK1234ABC": {"vehicle_type": "car", "make": "Toyota", "model": "Avanza", "color": "white", "annual_tax_due": "2027-03-12", "annual_validation_until": "2027-03-12", "stnk_valid_until": "2031-03-12"},
    "DK5678XYZ": {"vehicle_type": "motorbike", "make": "Honda", "model": "Vario", "color": "black", "annual_tax_due": "2026-03-12", "annual_validation_until": "2026-03-12", "stnk_valid_until": "2030-03-12"},
    "DK9012BUS": {"vehicle_type": "bus", "make": "Hino", "model": "Bus contoh", "color": "blue", "annual_tax_due": "2027-08-20", "annual_validation_until": "2027-08-20", "stnk_valid_until": "2026-08-20"},
}


def normalize_plate(text: str) -> str:
    # Ambiguous OCR characters stay unchanged; replacing O/0 can select another record.
    return re.sub(r"[\s-]+", "", text.upper().strip())


def plate_syntax(text: str) -> dict:
    nrkb = normalize_plate(text)
    match = PLATE_PATTERN.fullmatch(nrkb)
    return {"nrkb": nrkb, "valid": bool(match), "bali": bool(match and match[1] == "DK")}


class AdministrativeSource(Protocol):
    def lookup(self, nrkb: str) -> dict | None: ...


class SyntheticSource:
    def lookup(self, nrkb: str) -> dict | None:
        record = SYNTHETIC_RECORDS.get(nrkb)
        return dict(record) if record else None


class VerificationService:
    def __init__(self, source: AdministrativeSource | None = None):
        self.source = source or SyntheticSource()

    def verify(self, text: str, *, confirmed=False, confidence=None, vehicle_confidence=None,
               plate_confidence=None, observed=None, today: date | None = None) -> dict:
        syntax = plate_syntax(text)
        result = {**syntax, "source": "SYNTHETIC_RESEARCH_DATABASE", "official": False,
                  "decision": "REVIEW", "record": None, "mismatches": []}
        if not syntax["valid"]:
            return {**result, "reason": "NRKB belum lengkap. Periksa kode wilayah, angka, dan seri huruf."}
        if not syntax["bali"]:
            return {**result, "reason": "NRKB di luar lingkup DK Bali. Perlu pemeriksaan manual."}
        if not confirmed and (confidence is None or confidence < 0.85 or
                              vehicle_confidence is None or vehicle_confidence < 0.5 or
                              plate_confidence is None or plate_confidence < 0.7):
            return {**result, "reason": "Bukti atau skor belum cukup. Konfirmasikan NRKB sebelum pencocokan."}
        record = self.source.lookup(syntax["nrkb"])
        if record is None:
            return {**result, "decision": "NO_MATCH", "reason": "NRKB tidak ditemukan dalam data sintetis. Ini bukan bukti status administrasi."}
        now = today or datetime.now(timezone(timedelta(hours=8))).date()
        record["annual_tax_status"] = "ACTIVE" if date.fromisoformat(record["annual_tax_due"]) >= now else "OVERDUE"
        record["annual_validation_status"] = "ACTIVE" if date.fromisoformat(record["annual_validation_until"]) >= now else "EXPIRED"
        record["stnk_status"] = "VALID" if date.fromisoformat(record["stnk_valid_until"]) >= now else "EXPIRED"
        mismatches = [key for key in ("vehicle_type", "make", "model", "color")
                      if observed and observed.get(key) not in (None, "unknown") and
                      observed[key].casefold() != record[key].casefold()]
        return {**result, "decision": "REVIEW" if mismatches else "MATCH", "record": record,
                "mismatches": mismatches, "checked_on": now.isoformat(),
                "confirmation": "human" if confirmed else "thresholds",
                "reason": "Atribut teramati berbeda dari data sintetis." if mismatches else "NRKB cocok dengan rekaman sintetis, bukan verifikasi pemerintah."}

"""Pencocokan ke data buatan untuk demonstrasi; tidak terhubung ke pemerintah."""

import math
import re
from datetime import date, datetime, timedelta, timezone


def plate_syntax(text):
    nrkb = re.sub(r"[\s-]+", "", str(text).upper().strip())
    match = re.fullmatch(r"([A-Z]{1,2})([0-9]{1,4})([A-Z]{1,3})", nrkb)
    return {
        "nrkb": nrkb,
        "valid": bool(match),
        "bali": bool(match and match[1] == "DK"),
    }


class SyntheticVerifier:
    """Menahan pencocokan sampai bukti cukup atau NRKB dikonfirmasi manusia."""

    def __init__(self):
        self.records = {
            "DK1234ABC": {
                "vehicle_type": "car",
                "make": "Toyota",
                "model": "Avanza",
                "color": "white",
                "annual_tax_due": "2027-03-12",
                "annual_validation_until": "2027-03-12",
                "stnk_valid_until": "2031-03-12",
            },
            "DK5678XYZ": {
                "vehicle_type": "motorbike",
                "make": "Honda",
                "model": "Vario",
                "color": "black",
                "annual_tax_due": "2026-03-12",
                "annual_validation_until": "2026-03-12",
                "stnk_valid_until": "2030-03-12",
            },
        }

    def verify(
        self,
        text,
        confirmed=False,
        ocr_score=None,
        vehicle_score=None,
        plate_score=None,
        observed=None,
        today=None,
    ):
        syntax = plate_syntax(text)
        result = {
            **syntax,
            "source": "SYNTHETIC",
            "official": False,
            "decision": "REVIEW",
            "record": None,
            "mismatches": [],
        }
        if not syntax["valid"] or not syntax["bali"]:
            return {
                **result,
                "reason": "Periksa format NRKB dan lingkup kode DK secara manual.",
            }
        scores = (ocr_score, vehicle_score, plate_score)
        valid_scores = all(
            isinstance(value, (int, float)) and math.isfinite(value) and 0 <= value <= 1
            for value in scores
        )
        if not confirmed and (
            not valid_scores
            or any(
                value < threshold for value, threshold in zip(scores, (0.85, 0.5, 0.7))
            )
        ):
            return {
                **result,
                "reason": "Bukti belum cukup; konfirmasikan NRKB sebelum pencocokan.",
            }
        record = self.records.get(syntax["nrkb"])
        if record is None:
            return {
                **result,
                "decision": "NO_MATCH",
                "reason": "Tidak ditemukan dalam data buatan.",
            }
        record = dict(record)
        today = today or datetime.now(timezone(timedelta(hours=8))).date()
        for field, status in (
            ("annual_tax_due", "annual_tax_status"),
            ("annual_validation_until", "annual_validation_status"),
            ("stnk_valid_until", "stnk_status"),
        ):
            record[status] = (
                "ACTIVE" if date.fromisoformat(record[field]) >= today else "EXPIRED"
            )
        mismatches = [
            key
            for key, value in (observed or {}).items()
            if key in record
            and value not in (None, "unknown")
            and str(value).casefold() != str(record[key]).casefold()
        ]
        return {
            **result,
            "decision": "REVIEW" if mismatches else "MATCH",
            "record": record,
            "mismatches": mismatches,
            "checked_on": today.isoformat(),
            "reason": "Atribut berbeda; perlu tinjauan."
            if mismatches
            else "Cocok dengan data buatan, bukan verifikasi pemerintah.",
        }

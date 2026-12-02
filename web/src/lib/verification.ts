import { normalizePlate, isPlate } from "./plate-text";
import type { AdminRecord, VehicleType, Verification } from "./types";

type Observed = Partial<
  Record<"vehicle_type" | "make" | "model" | "color", string>
>;
export type VerificationInput = {
  nrkb: string;
  confirmed: boolean;
  observed: Observed | null;
};
export type VehicleDatabaseRecord = Pick<
  AdminRecord,
  | "make"
  | "model"
  | "vehicle_type"
  | "color"
  | "annual_tax_due"
  | "annual_validation_until"
  | "stnk_valid_until"
> & { nrkb: string };
export function parseVerificationInput(
  value: unknown,
): VerificationInput | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const body = value as Record<string, unknown>;
  if (
    typeof body.nrkb !== "string" ||
    !body.nrkb.trim() ||
    body.nrkb.length > 24
  )
    return null;
  if (body.confirmed !== undefined && typeof body.confirmed !== "boolean")
    return null;
  const observed: Observed = {};
  if (body.observed != null) {
    if (typeof body.observed !== "object" || Array.isArray(body.observed))
      return null;
    for (const key of ["vehicle_type", "make", "model", "color"] as const) {
      const field = (body.observed as Record<string, unknown>)[key];
      if (field == null) continue;
      if (typeof field !== "string" || field.length > 100) return null;
      observed[key] = field.trim();
    }
  }
  return {
    nrkb: normalizePlate(body.nrkb),
    confirmed: body.confirmed === true,
    observed: Object.keys(observed).length ? observed : null,
  };
}
export function baliDate(now = new Date()) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Makassar",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now);
}
export async function verifyPlate(
  input: VerificationInput,
  lookup: (nrkb: string) => Promise<VehicleDatabaseRecord | null>,
  today = baliDate(),
): Promise<Verification> {
  const base: Verification = {
    decision: "REVIEW",
    reason: "",
    record: null,
    mismatches: [],
    source: "NEON_SYNTHETIC_DATABASE",
    official: false,
  };
  if (!isPlate(input.nrkb))
    return {
      ...base,
      reason:
        "Nomor pelat belum lengkap. Isi kode wilayah, angka, dan seri huruf, misalnya DK 1234 ABC.",
    };
  if (!input.nrkb.startsWith("DK"))
    return {
      ...base,
      reason:
        "Data contoh hanya mencakup pelat DK Bali. Periksa kembali kode wilayahnya.",
    };
  if (!input.confirmed)
    return {
      ...base,
      reason:
        "Periksa atau koreksi nomor pelat, lalu centang konfirmasi sebelum mencocokkan.",
    };
  const stored = await lookup(input.nrkb);
  if (!stored)
    return {
      ...base,
      decision: "NO_MATCH",
      reason:
        "Nomor pelat tidak ada dalam tiga data contoh. Coba salah satu nomor contoh di atas. Hasil ini tidak menunjukkan status kendaraan resmi.",
    };
  const record: AdminRecord = {
    make: stored.make,
    model: stored.model,
    vehicle_type: stored.vehicle_type as VehicleType,
    color: stored.color,
    annual_tax_due: stored.annual_tax_due,
    annual_tax_status: stored.annual_tax_due >= today ? "ACTIVE" : "OVERDUE",
    annual_validation_until: stored.annual_validation_until,
    annual_validation_status:
      stored.annual_validation_until >= today ? "ACTIVE" : "EXPIRED",
    stnk_valid_until: stored.stnk_valid_until,
    stnk_status: stored.stnk_valid_until >= today ? "VALID" : "EXPIRED",
  };
  const mismatches = (
    ["vehicle_type", "make", "model", "color"] as const
  ).filter((key) => {
    const observed = input.observed?.[key];
    return (
      observed &&
      observed !== "unknown" &&
      observed.toLowerCase() !== record[key].toLowerCase()
    );
  });
  return {
    ...base,
    decision: mismatches.length ? "REVIEW" : "MATCH",
    record,
    mismatches,
    reason: mismatches.length
      ? "Ada detail kendaraan yang berbeda dari data contoh. Periksa kembali hasil pada foto."
      : "Nomor pelat cocok dengan data contoh buatan. Ini bukan verifikasi pemerintah.",
  };
}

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
        "NRKB belum lengkap. Periksa kode wilayah, angka, dan seri huruf.",
    };
  if (!input.nrkb.startsWith("DK"))
    return {
      ...base,
      reason: "NRKB di luar lingkup DK Bali. Perlu pemeriksaan manual.",
    };
  if (!input.confirmed)
    return {
      ...base,
      reason:
        "Periksa atau koreksi NRKB, lalu centang konfirmasi sebelum pencocokan.",
    };
  const stored = await lookup(input.nrkb);
  if (!stored)
    return {
      ...base,
      decision: "NO_MATCH",
      reason:
        "NRKB tidak ditemukan dalam data sintetis Neon. Ini bukan bukti status administrasi.",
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
      ? "Atribut teramati berbeda dari data sintetis Neon."
      : "NRKB cocok dengan rekaman sintetis di Neon, bukan verifikasi pemerintah.",
  };
}

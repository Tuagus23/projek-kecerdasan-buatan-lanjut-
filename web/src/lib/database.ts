import "server-only";
import { neon } from "@neondatabase/serverless";
import type { DatabaseHealth } from "./types";
import type { VehicleDatabaseRecord } from "./verification";

export function databaseConfigured() {
  return Boolean(
    process.env.DATABASE_URL?.trim() || process.env.POSTGRES_URL?.trim(),
  );
}
function database() {
  const url =
    process.env.DATABASE_URL?.trim() || process.env.POSTGRES_URL?.trim();
  if (!url) throw new Error("DATABASE_NOT_CONFIGURED");
  // Initialize on demand: builds do not query the database or expose this URL.
  return neon(url, {
    fetchOptions: { signal: AbortSignal.timeout(10000), cache: "no-store" },
  });
}
export async function findSyntheticVehicle(
  nrkb: string,
): Promise<VehicleDatabaseRecord | null> {
  const sql = database();
  const rows = await sql`
    SELECT nrkb, vehicle_type, make, model, color,
           annual_tax_due::text, annual_validation_until::text, stnk_valid_until::text
    FROM lajur.vehicle_records
    WHERE nrkb = ${nrkb} AND data_source = 'synthetic'
    LIMIT 1
  `;
  return (rows[0] as VehicleDatabaseRecord | undefined) ?? null;
}
export async function readDatabaseHealth(): Promise<DatabaseHealth> {
  const sql = database();
  const rows =
    await sql`SELECT count(*)::integer AS records FROM lajur.vehicle_records WHERE data_source = 'synthetic'`;
  return {
    status: "connected",
    provider: "neon",
    data_source: "synthetic",
    records: Number(rows[0].records),
    official_connected: false,
  };
}
export function logDatabaseError(operation: string, error: unknown) {
  // Raw driver errors can contain connection details. Log only the operation/code.
  const code =
    error &&
    typeof error === "object" &&
    "code" in error &&
    typeof error.code === "string" &&
    /^[A-Z0-9_]{1,40}$/.test(error.code)
      ? error.code
      : "QUERY_FAILED";
  console.error(`[database] ${operation}: ${code}`);
}

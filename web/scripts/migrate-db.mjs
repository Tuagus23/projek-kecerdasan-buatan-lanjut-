import { neon } from "@neondatabase/serverless";
import nextEnv from "@next/env";
nextEnv.loadEnvConfig(process.cwd());
const url =
  process.env.DATABASE_URL_UNPOOLED?.trim() ||
  process.env.DATABASE_URL?.trim() ||
  process.env.POSTGRES_URL?.trim();
if (!url) {
  console.error(
    "Neon migration: DATABASE_URL is required. Connection values are never printed.",
  );
  process.exit(1);
}
const marker = "Lajur synthetic vehicle records v1";
try {
  const sql = neon(url, {
    fetchOptions: { signal: AbortSignal.timeout(30000) },
  });
  // Inspect names/ownership before writing; never select existing business rows.
  const existing =
    await sql`SELECT obj_description(to_regclass('lajur.vehicle_records'), 'pg_class') AS marker, to_regclass('lajur.vehicle_records')::text AS name`;
  if (existing[0].name && existing[0].marker !== marker)
    throw new Error("TABLE_NAME_COLLISION");
  const seed = [
    [
      "DK1234ABC",
      "car",
      "Toyota",
      "Avanza",
      "white",
      "2027-03-12",
      "2027-03-12",
      "2031-03-12",
    ],
    [
      "DK5678XYZ",
      "motorbike",
      "Honda",
      "Vario",
      "black",
      "2026-03-12",
      "2026-03-12",
      "2030-03-12",
    ],
    [
      "DK9012BUS",
      "bus",
      "Hino",
      "Bus contoh",
      "blue",
      "2027-08-20",
      "2027-08-20",
      "2026-08-20",
    ],
  ];
  await sql.transaction([
    sql`SELECT pg_advisory_xact_lock(hashtext('lajur-schema-v1'))`,
    sql`CREATE SCHEMA IF NOT EXISTS lajur`,
    sql`CREATE TABLE IF NOT EXISTS lajur.vehicle_records (
      nrkb text PRIMARY KEY CHECK (nrkb ~ '^DK[0-9]{1,4}[A-Z]{1,3}$'),
      vehicle_type text NOT NULL CHECK (vehicle_type IN ('car', 'motorbike', 'bus', 'truck')),
      make text NOT NULL, model text NOT NULL, color text NOT NULL,
      annual_tax_due date NOT NULL, annual_validation_until date NOT NULL, stnk_valid_until date NOT NULL,
      data_source text NOT NULL DEFAULT 'synthetic' CHECK (data_source = 'synthetic'),
      created_at timestamptz NOT NULL DEFAULT now()
    )`,
    sql.query(
      "COMMENT ON TABLE lajur.vehicle_records IS 'Lajur synthetic vehicle records v1'",
    ),
    ...seed.map(
      ([nrkb, type, make, model, color, tax, validation, stnk]) => sql`
      INSERT INTO lajur.vehicle_records (nrkb, vehicle_type, make, model, color, annual_tax_due, annual_validation_until, stnk_valid_until)
      VALUES (${nrkb}, ${type}, ${make}, ${model}, ${color}, ${tax}::date, ${validation}::date, ${stnk}::date)
      ON CONFLICT (nrkb) DO NOTHING
    `,
    ),
  ]);
  const rows =
    await sql`SELECT count(*)::integer AS records FROM lajur.vehicle_records WHERE data_source = 'synthetic'`;
  console.log(
    `Neon migration complete: lajur.vehicle_records ready; ${rows[0].records} synthetic records. Existing records were not overwritten.`,
  );
} catch (error) {
  const code =
    typeof error?.code === "string" && /^[A-Z0-9_]{1,40}$/.test(error.code)
      ? error.code
      : error?.message === "TABLE_NAME_COLLISION"
        ? "TABLE_NAME_COLLISION"
        : "MIGRATION_FAILED";
  console.error(
    `Neon migration failed: ${code}. Inspect the database connection/schema; no credentials are printed.`,
  );
  process.exit(1);
}

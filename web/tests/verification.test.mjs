import test from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
const compiled = await build({
  entryPoints: [
    fileURLToPath(new URL("../src/lib/verification.ts", import.meta.url)),
  ],
  bundle: true,
  write: false,
  platform: "node",
  format: "esm",
});
const { parseVerificationInput, verifyPlate, baliDate } = await import(
  `data:text/javascript;base64,${Buffer.from(compiled.outputFiles[0].text).toString("base64")}`
);
const record = {
  nrkb: "DK1234ABC",
  vehicle_type: "car",
  make: "Toyota",
  model: "Avanza",
  color: "white",
  annual_tax_due: "2027-03-12",
  annual_validation_until: "2027-03-12",
  stnk_valid_until: "2031-03-12",
};
test("validates the request shape and requires an actual confirmation boolean", () => {
  for (const input of [
    null,
    [],
    { nrkb: 123 },
    { nrkb: "" },
    { nrkb: "DK1234ABC", confirmed: "true" },
    { nrkb: "DK1234ABC", observed: { color: [] } },
  ])
    assert.equal(parseVerificationInput(input), null);
  assert.deepEqual(
    parseVerificationInput({
      nrkb: " dk 1234 abc ",
      confirmed: true,
      observed: { vehicle_type: "car" },
    }),
    { nrkb: "DK1234ABC", confirmed: true, observed: { vehicle_type: "car" } },
  );
});
test("unconfirmed, incomplete, and non-DK plates never query the database", async () => {
  let queries = 0;
  const lookup = async () => {
    queries++;
    return record;
  };
  for (const [nrkb, confirmed] of [
    ["DK1234ABC", false],
    ["DK12O4ABC", true],
    ["B1234ABC", true],
    ["DK1234ABC' OR 1=1", true],
  ]) {
    const result = await verifyPlate(
      { nrkb, confirmed, observed: null },
      lookup,
      "2026-12-02",
    );
    assert.equal(result.decision, "REVIEW");
    assert.equal(result.record, null);
  }
  assert.equal(queries, 0);
});
test("confirmed lookup uses the database result and labels it synthetic", async () => {
  const result = await verifyPlate(
    { nrkb: "DK1234ABC", confirmed: true, observed: null },
    async (nrkb) => {
      assert.equal(nrkb, "DK1234ABC");
      return record;
    },
    "2026-12-02",
  );
  assert.equal(result.decision, "MATCH");
  assert.equal(result.source, "NEON_SYNTHETIC_DATABASE");
  assert.equal(result.official, false);
  assert.equal(result.record.make, "Toyota");
});
test("missing records and attribute mismatches remain distinct", async () => {
  const missing = await verifyPlate(
    { nrkb: "DK9999QQQ", confirmed: true, observed: null },
    async () => null,
    "2026-12-02",
  );
  assert.equal(missing.decision, "NO_MATCH");
  assert.equal(missing.record, null);
  const mismatch = await verifyPlate(
    {
      nrkb: "DK1234ABC",
      confirmed: true,
      observed: { vehicle_type: "motorbike", color: "unknown" },
    },
    async () => record,
    "2026-12-02",
  );
  assert.equal(mismatch.decision, "REVIEW");
  assert.deepEqual(mismatch.mismatches, ["vehicle_type"]);
});
test("annual obligations are independent from STNK expiry and include due date", async () => {
  const result = await verifyPlate(
    { nrkb: "DK1234ABC", confirmed: true, observed: null },
    async () => ({
      ...record,
      annual_tax_due: "2026-03-12",
      annual_validation_until: "2026-12-02",
      stnk_valid_until: "2030-03-12",
    }),
    "2026-12-02",
  );
  assert.equal(result.record.annual_tax_status, "OVERDUE");
  assert.equal(result.record.annual_validation_status, "ACTIVE");
  assert.equal(result.record.stnk_status, "VALID");
  assert.equal(baliDate(new Date("2026-12-01T16:30:00Z")), "2026-12-02");
});
test("a database failure cannot become a successful match or missing-record verdict", async () => {
  await assert.rejects(
    verifyPlate(
      { nrkb: "DK1234ABC", confirmed: true, observed: null },
      async () => {
        throw new Error("unavailable");
      },
      "2026-12-02",
    ),
    /unavailable/,
  );
});

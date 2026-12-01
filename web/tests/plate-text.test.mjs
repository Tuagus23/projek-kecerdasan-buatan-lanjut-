import test from "node:test";
import assert from "node:assert/strict";
import {
  normalizePlate,
  isPlate,
  plateCandidates,
  clampRegion,
} from "../src/lib/plate-text.ts";
const word = (text, x, y = 10, width = 40, confidence = 90) => ({
  text,
  confidence,
  bbox: { x0: x, y0: y, x1: x + width, y1: y + 24 },
});
test("normalization preserves ambiguous OCR characters instead of inventing digits", () => {
  assert.equal(normalizePlate(" dk 1234 abc "), "DK1234ABC");
  assert.equal(normalizePlate("DK12O4ABC"), "DK12O4ABC");
  assert.equal(isPlate("DK12O4ABC"), false);
  assert.equal(isPlate("DK 1234 ABC"), true);
  for (const invalid of [
    "DK",
    "1234",
    "DK1234",
    "DK1234ABC9999",
    "DK1234ABC!",
    "DK00000ABC",
  ])
    assert.equal(isPlate(invalid), false);
});
test("joins only neighbouring words in spatial order", () => {
  const candidates = plateCandidates([
    word("ABC", 130),
    word("DK", 10),
    word("1234", 65, 10, 55, 86),
  ]);
  assert.equal(candidates[0].nrkb, "DK1234ABC");
  assert.equal(candidates[0].confidence, 0.86);
  assert.deepEqual(candidates[0].box, [10, 10, 170, 34]);
});
test("does not combine remote signs or expiry dates into a plate", () => {
  assert.deepEqual(
    plateCandidates([word("DK", 10), word("1234", 600), word("ABC", 1000)]),
    [],
  );
  assert.deepEqual(
    plateCandidates([word("DK1234", 10), word("03.27", 35, 50)]),
    [],
  );
  assert.deepEqual(
    plateCandidates([word("DK", 10), word("1234", 600), word("ABC", 200, 50)]),
    [],
  );
});
test("reads aligned two-row motorcycle plates", () => {
  const candidates = plateCandidates([
    word("DK", 10),
    word("1234", 65, 10, 70),
    word("ABC", 45, 45, 60),
  ]);
  assert.equal(candidates[0].nrkb, "DK1234ABC");
  assert.deepEqual(candidates[0].box, [10, 10, 135, 69]);
  assert.deepEqual(
    plateCandidates([word("DK1234", 10), word("ABC", 300, 45)]),
    [],
  );
});
test("rejects low quality text and deduplicates the same reading", () => {
  assert.deepEqual(plateCandidates([word("DK1234ABC", 10, 10, 160, 12)]), []);
  assert.equal(
    plateCandidates([
      word("DK1234ABC", 10, 10, 160),
      word("DK1234ABC", 10, 60, 160, 95),
    ]).length,
    1,
  );
});
test("clamps reversed and out-of-image regions to actual pixels", () => {
  assert.deepEqual(clampRegion([110, 90, -20, -30], 100, 80), [0, 0, 100, 80]);
  assert.deepEqual(clampRegion([100, 80, 100, 80], 100, 80), [99, 79, 100, 80]);
});

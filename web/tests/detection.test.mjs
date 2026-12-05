import test from "node:test";
import assert from "node:assert/strict";
import { detect, validateDetectionThreshold } from "../src/lib/detection.ts";

test("default threshold keeps multiple vehicles and lowering it recovers candidates", () => {
  const boxes = new Float32Array([
    0, 0, 0.2, 0.2, 0.3, 0.3, 0.5, 0.5, 0.6, 0.6, 0.8, 0.8,
  ]);
  const scores = new Float32Array([0.8, 0, 0, 0, 0, 0.5, 0, 0, 0, 0, 0.2, 0]);
  assert.deepEqual(
    detect(boxes, scores).map((item) => item.label),
    ["bus", "car"],
  );
  const candidates = detect(boxes, scores, 0.1);
  assert.deepEqual(
    candidates.map((item) => item.label),
    ["bus", "car", "motorbike"],
  );
  for (const threshold of [0.1, 0.2, 0.3, 0.5, 0.9]) {
    assert.deepEqual(
      candidates.filter((item) => item.score >= threshold),
      detect(boxes, scores, threshold),
      "cached candidates must match rerunning postprocessing at the selected threshold",
    );
  }
});

test("NMS keeps the strongest overlapping box per class and preserves separate objects", () => {
  const boxes = new Float32Array([
    0, 0, 0.4, 0.4, 0.01, 0.01, 0.41, 0.41, 0.6, 0.6, 1, 1,
  ]);
  const scores = new Float32Array([0, 0.7, 0, 0, 0, 0.8, 0, 0, 0, 0, 0, 0.6]);
  const result = detect(boxes, scores);
  assert.deepEqual(
    result.map((item) => item.label),
    ["car", "truck"],
  );
  assert.ok(Math.abs(result[0].box[0] - 0.01) < 1e-6);
});

test("invalid thresholds and malformed tensors fail instead of producing misleading results", () => {
  for (const value of [NaN, Infinity, -1, 0, 0.09, 0.91, 1])
    assert.throws(() => validateDetectionThreshold(value), /10% dan 90%/);
  for (const value of [0.1, 0.5, 0.9])
    assert.doesNotThrow(() => validateDetectionThreshold(value));
  assert.throws(
    () => detect(new Float32Array(3), new Float32Array(4)),
    /output model/,
  );
  assert.throws(
    () => detect(new Float32Array(4), new Float32Array(3)),
    /output model/,
  );
});

test("degenerate boxes and non-finite scores cannot become displayed vehicles", () => {
  assert.deepEqual(
    detect(
      new Float32Array([0.4, 0.4, 0.2, 0.2, 0, 0, 1, 1]),
      new Float32Array([0.9, 0, 0, 0, NaN, Infinity, 0, 0]),
    ),
    [],
  );
});

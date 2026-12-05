import type { Box, Vehicle, VehicleType } from "./types";

export const DEFAULT_DETECTION_THRESHOLD = 0.5;
export const MIN_DETECTION_THRESHOLD = 0.1;
export const MAX_DETECTION_THRESHOLD = 0.9;

export function validateDetectionThreshold(threshold: number) {
  if (
    !Number.isFinite(threshold) ||
    threshold < MIN_DETECTION_THRESHOLD ||
    threshold > MAX_DETECTION_THRESHOLD
  )
    throw new Error("Batas skor deteksi harus antara 10% dan 90%.");
}

const labels: VehicleType[] = ["bus", "car", "motorbike", "truck"];

function overlap(a: Box, b: Box) {
  const area = (box: Box) => (box[2] - box[0]) * (box[3] - box[1]);
  const intersection =
    Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) *
    Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
  return intersection / (area(a) + area(b) - intersection);
}

export function detect(
  boxes: Float32Array,
  scores: Float32Array,
  threshold = DEFAULT_DETECTION_THRESHOLD,
): Array<Vehicle & { box: Box; score: number }> {
  validateDetectionThreshold(threshold);
  const count = boxes.length / 4;
  if (!Number.isInteger(count) || scores.length !== count * labels.length)
    throw new Error("Bentuk output model tidak sesuai.");
  const output: Array<Vehicle & { box: Box; score: number }> = [];
  for (const [classIndex, label] of labels.entries()) {
    const candidates: typeof output = [];
    for (let index = 0; index < count; index++) {
      const score = scores[index * labels.length + classIndex];
      if (!Number.isFinite(score) || score < threshold) continue;
      const box = Array.from(
        boxes.subarray(index * 4, index * 4 + 4),
        (value) => Math.max(0, Math.min(1, value)),
      ) as Box;
      if (box[2] > box[0] && box[3] > box[1])
        candidates.push({ box, label, score });
    }
    const kept: typeof output = [];
    for (const candidate of candidates
      .sort((a, b) => b.score - a.score)
      .slice(0, 300)) {
      if (
        kept.every((existing) => overlap(existing.box, candidate.box) <= 0.55)
      )
        kept.push(candidate);
    }
    output.push(...kept);
  }
  return output.sort((a, b) => b.score - a.score).slice(0, 300);
}

import { env, InferenceSession, Tensor } from "onnxruntime-web/wasm";
import type {
  Box,
  BrowserMode,
  BrowserResult,
  InferenceRequest,
  InferenceResponse,
  Vehicle,
  VehicleType,
} from "./types";
type WorkerScope = {
  location: { origin: string };
  postMessage: (data: InferenceResponse) => void;
  addEventListener: (
    type: "message",
    listener: (event: MessageEvent<InferenceRequest>) => void,
  ) => void;
};
const scope = self as unknown as WorkerScope;
const labels: VehicleType[] = ["bus", "car", "motorbike"];
const detectionLabels: VehicleType[] = [...labels, "truck"];
const model = {
  detection: { size: 320, filename: "detector.onnx" },
  classification: { size: 224, filename: "classifier.onnx" },
};
env.wasm.numThreads = 1;
env.wasm.initTimeout = 30000;
env.wasm.wasmPaths = {
  mjs: `${scope.location.origin}/runtime/ort-wasm-simd-threaded.mjs`,
  wasm: `${scope.location.origin}/runtime/ort-wasm-simd-threaded.wasm`,
};
const sessions = new Map<BrowserMode, InferenceSession>();
async function sessionFor(mode: BrowserMode) {
  const current = sessions.get(mode);
  if (current) return current;
  const session = await InferenceSession.create(
    `${scope.location.origin}/models/${model[mode].filename}?schema=2`,
    { executionProviders: ["wasm"] },
  );
  sessions.set(mode, session);
  return session;
}
function overlap(a: Box, b: Box) {
  const area = (box: Box) => (box[2] - box[0]) * (box[3] - box[1]);
  const intersection =
    Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) *
    Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
  return intersection / (area(a) + area(b) - intersection);
}
function detect(
  boxes: Float32Array,
  scores: Float32Array,
): Array<Vehicle & { box: Box }> {
  const count = boxes.length / 4;
  if (
    !Number.isInteger(count) ||
    scores.length !== count * detectionLabels.length
  )
    throw new Error("Bentuk output model tidak sesuai.");
  const output: Array<Vehicle & { box: Box; score: number }> = [];
  for (const [classIndex, label] of detectionLabels.entries()) {
    const candidates: typeof output = [];
    for (let index = 0; index < count; index++) {
      const score = scores[index * detectionLabels.length + classIndex];
      if (score < 0.5) continue;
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
async function run({ id, mode, width, height, pixels }: InferenceRequest) {
  try {
    if (!sessions.has(mode)) scope.postMessage({ id, status: "loading" });
    const session = await sessionFor(mode);
    scope.postMessage({ id, status: "analyzing" });
    const size = model[mode].size;
    const tensor = new Tensor("float32", pixels, [1, 3, size, size]);
    try {
      const tensors = await session.run({ image: tensor });
      try {
        const result: BrowserResult = { mode, width, height };
        if (mode === "detection")
          result.detections = detect(
            tensors.boxes.data as Float32Array,
            tensors.scores.data as Float32Array,
          );
        else
          result.scores = labels
            .map((label, index) => ({
              label,
              score: Number(tensors.scores.data[index]),
            }))
            .sort((a, b) => b.score - a.score);
        scope.postMessage({ id, result });
      } finally {
        Object.values(tensors).forEach((output) => output.dispose());
      }
    } finally {
      tensor.dispose();
    }
  } catch {
    scope.postMessage({
      id,
      error:
        "Model belum dapat dijalankan. Periksa koneksi, muat ulang halaman, lalu coba lagi.",
    });
  }
}
let queue = Promise.resolve();
scope.addEventListener("message", (event) => {
  queue = queue.then(() => run(event.data));
});

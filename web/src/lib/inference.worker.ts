import { env, InferenceSession, Tensor } from "onnxruntime-web/wasm";
import type {
  BrowserMode,
  BrowserResult,
  InferenceRequest,
  InferenceResponse,
  VehicleType,
} from "./types";
import { detect } from "./detection";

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
async function run({
  id,
  mode,
  width,
  height,
  pixels,
  scoreThreshold,
}: InferenceRequest) {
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
            scoreThreshold,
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

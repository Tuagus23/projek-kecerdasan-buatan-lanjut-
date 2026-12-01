import { env, InferenceSession, Tensor } from 'onnxruntime-web/wasm';
import wasmModule from 'onnxruntime-web/ort-wasm-simd-threaded.mjs?url';
import wasmBinary from 'onnxruntime-web/ort-wasm-simd-threaded.wasm?url';

const LABELS = ['bus', 'car', 'motorbike'];
const DETECTION_LABELS = [...LABELS, 'truck'];
const DETECTION_THRESHOLD = 0.5;
const OVERLAP_THRESHOLD = 0.55;
const DETECTION_LIMIT = 300;
const MODEL = {
  detection: { size: 320, filename: 'detector.onnx' },
  classification: { size: 224, filename: 'classifier.onnx' },
};

env.wasm.numThreads = 1;
env.wasm.initTimeout = 30_000;
env.wasm.wasmPaths = {
  mjs: new URL(wasmModule, self.location.href).href,
  wasm: new URL(wasmBinary, self.location.href).href,
};

const sessions = new Map();
let queue = Promise.resolve();

async function sessionFor(mode) {
  if (!sessions.has(mode)) {
    const modelUrl = new URL(`${import.meta.env.BASE_URL}models/${MODEL[mode].filename}?schema=2`, self.location.origin);
    const session = await InferenceSession.create(modelUrl.href, { executionProviders: ['wasm'] });
    sessions.set(mode, session);
  }
  return sessions.get(mode);
}

const descendingScores = (left, right) => right.score - left.score;
const clampCoordinate = (value) => Math.min(1, Math.max(0, value));

function overlap(first, second) {
  const width = Math.max(0, Math.min(first[2], second[2]) - Math.max(first[0], second[0]));
  const height = Math.max(0, Math.min(first[3], second[3]) - Math.max(first[1], second[1]));
  const intersection = width * height;
  const area = ([left, top, right, bottom]) => (right - left) * (bottom - top);
  return intersection / (area(first) + area(second) - intersection);
}

function detectedVehicles(boxes, scores) {
  const count = boxes.length / 4;
  if (!Number.isInteger(count) || scores.length !== count * DETECTION_LABELS.length) {
    throw new Error('Unexpected detector output shape.');
  }

  const detections = [];
  for (const [classIndex, label] of DETECTION_LABELS.entries()) {
    const candidates = [];
    for (let index = 0; index < count; index += 1) {
      const score = scores[index * DETECTION_LABELS.length + classIndex];
      if (!(score >= DETECTION_THRESHOLD)) continue;

      const box = Array.from(boxes.subarray(index * 4, index * 4 + 4), clampCoordinate);
      if (box[2] > box[0] && box[3] > box[1]) candidates.push({ box, label, score });
    }

    const kept = [];
    for (const candidate of candidates.sort(descendingScores).slice(0, DETECTION_LIMIT)) {
      if (kept.every((existing) => overlap(existing.box, candidate.box) <= OVERLAP_THRESHOLD)) {
        kept.push(candidate);
      }
    }
    detections.push(...kept);
  }
  return detections.sort(descendingScores).slice(0, DETECTION_LIMIT);
}

async function run({ id, mode, width, height, pixels }) {
  let session;
  try {
    if (!sessions.has(mode)) self.postMessage({ id, status: 'loading' });
    session = await sessionFor(mode);
  } catch (error) {
    console.error('Failed to load vehicle model', error);
    self.postMessage({ id, error: 'Model gagal dimuat. Periksa koneksi, lalu coba lagi.' });
    return;
  }

  try {
    self.postMessage({ id, status: 'analyzing' });
    const { size } = MODEL[mode];
    const input = new Tensor('float32', pixels, [1, 3, size, size]);
    const result = await session.run({ image: input });
    const output = { mode, width, height };

    if (mode === 'detection') {
      output.detections = detectedVehicles(result.boxes.data, result.scores.data);
    } else {
      output.scores = LABELS.map((label, index) => ({ label, score: result.scores.data[index] }))
        .sort(descendingScores);
    }
    self.postMessage({ id, result: output });
  } catch (error) {
    console.error('Failed to analyze vehicle photo', error);
    self.postMessage({ id, error: 'Foto gagal dianalisis. Coba gunakan foto lain.' });
  }
}

self.addEventListener('message', ({ data }) => {
  queue = queue.then(() => run(data));
});

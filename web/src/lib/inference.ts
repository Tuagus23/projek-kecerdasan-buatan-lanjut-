import {
  DEFAULT_DETECTION_THRESHOLD,
  validateDetectionThreshold,
} from "./detection";
import type { BrowserMode, BrowserResult, InferenceResponse } from "./types";
const INPUT_SIZE = { detection: 320, classification: 224 };
const MAX_IMAGE_PIXELS = 32_000_000;
const MAX_DETECTOR_EDGE = 1600;
type Pending = {
  resolve: (value: BrowserResult) => void;
  reject: (error: Error) => void;
  onStatus?: (status: string) => void;
};
const pending = new Map<number, Pending>();
let worker: Worker | undefined;
let nextRequest = 0;

function inferenceWorker() {
  if (worker) return worker;

  const instance = new Worker("/runtime/inference.worker.js?schema=3", {
    type: "module",
  });
  instance.addEventListener(
    "message",
    ({ data }: MessageEvent<InferenceResponse>) => {
      const request = pending.get(data.id);
      if (!request) return;
      if (data.status) {
        request.onStatus?.(data.status);
        return;
      }

      pending.delete(data.id);
      if (data.error) request.reject(new Error(data.error));
      else if (data.result) request.resolve(data.result);
    },
  );
  instance.addEventListener("error", () => {
    if (instance !== worker) return;

    instance.terminate();
    worker = undefined;
    for (const request of pending.values()) {
      request.reject(
        new Error(
          "Model gagal dijalankan di browser ini. Coba muat ulang halaman.",
        ),
      );
    }
    pending.clear();
  });
  worker = instance;
  return worker;
}

function runModel(
  mode: BrowserMode,
  width: number,
  height: number,
  pixels: Float32Array,
  onStatus?: (status: string) => void,
  scoreThreshold = DEFAULT_DETECTION_THRESHOLD,
): Promise<BrowserResult> {
  const engine = inferenceWorker();
  const id = ++nextRequest;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject, onStatus });
    try {
      engine.postMessage({ id, mode, width, height, pixels, scoreThreshold }, [
        pixels.buffer,
      ]);
    } catch (error) {
      pending.delete(id);
      reject(error);
    }
  });
}

function imageCanvas(width: number, height: number) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d", {
    alpha: false,
    willReadFrequently: true,
  });
  if (!context) throw new Error("Browser ini tidak dapat membaca piksel foto.");

  context.imageSmoothingQuality = "high";
  context.fillStyle = "white";
  context.fillRect(0, 0, width, height);
  return context;
}

function pixelPlanes(rgba: Uint8ClampedArray, width: number, height: number) {
  const planeSize = width * height;
  const planes = new Float32Array(3 * planeSize);
  for (let index = 0; index < planeSize; index += 1) {
    const pixel = index * 4;
    planes[index] = rgba[pixel] / 255;
    planes[planeSize + index] = rgba[pixel + 1] / 255;
    planes[2 * planeSize + index] = rgba[pixel + 2] / 255;
  }
  return planes;
}

function classificationPixels(
  image: CanvasImageSource,
  width: number,
  height: number,
) {
  const size = INPUT_SIZE.classification;
  const scale = 256 / Math.min(width, height);
  const cropWidth = size / scale;
  const cropHeight = size / scale;
  const context = imageCanvas(size, size);
  context.drawImage(
    image,
    (width - cropWidth) / 2,
    (height - cropHeight) / 2,
    cropWidth,
    cropHeight,
    0,
    0,
    size,
    size,
  );
  return pixelPlanes(context.getImageData(0, 0, size, size).data, size, size);
}

function resizeAxis(length: number, target: number) {
  return Array.from({ length: target }, (_, index) => {
    const center = ((index + 0.5) * length) / target - 0.5;
    const coordinate = Math.min(length - 1, Math.max(0, center));
    const lower = Math.floor(coordinate);
    return [lower, Math.min(length - 1, lower + 1), coordinate - lower];
  });
}

function detectionPixels(
  image: CanvasImageSource,
  width: number,
  height: number,
) {
  const scale = Math.min(1, MAX_DETECTOR_EDGE / Math.max(width, height));
  const sourceWidth = Math.max(1, Math.round(width * scale));
  const sourceHeight = Math.max(1, Math.round(height * scale));
  const context = imageCanvas(sourceWidth, sourceHeight);
  context.drawImage(image, 0, 0, sourceWidth, sourceHeight);
  const rgba = context.getImageData(0, 0, sourceWidth, sourceHeight).data;
  const size = INPUT_SIZE.detection;
  const planeSize = size * size;
  const pixels = new Float32Array(3 * planeSize);
  const columns = resizeAxis(sourceWidth, size);
  const rows = resizeAxis(sourceHeight, size);

  // SSDLite was trained with bilinear sampling at half-pixel centers, without antialiasing.
  for (let y = 0; y < size; y += 1) {
    const [top, bottom, vertical] = rows[y];
    for (let x = 0; x < size; x += 1) {
      const [left, right, horizontal] = columns[x];
      const upperLeft = (top * sourceWidth + left) * 4;
      const upperRight = (top * sourceWidth + right) * 4;
      const lowerLeft = (bottom * sourceWidth + left) * 4;
      const lowerRight = (bottom * sourceWidth + right) * 4;
      const index = y * size + x;
      for (let channel = 0; channel < 3; channel += 1) {
        const upper =
          rgba[upperLeft + channel] * (1 - horizontal) +
          rgba[upperRight + channel] * horizontal;
        const lower =
          rgba[lowerLeft + channel] * (1 - horizontal) +
          rgba[lowerRight + channel] * horizontal;
        pixels[channel * planeSize + index] =
          (upper * (1 - vertical) + lower * vertical) / 255;
      }
    }
  }
  return pixels;
}

export async function analyze(
  source: Blob,
  mode: BrowserMode,
  {
    onStatus,
    scoreThreshold = DEFAULT_DETECTION_THRESHOLD,
  }: {
    onStatus?: (status: string) => void;
    scoreThreshold?: number;
  } = {},
): Promise<BrowserResult> {
  if (mode === "detection") validateDetectionThreshold(scoreThreshold);
  const image = await createImageBitmap(source, {
    imageOrientation: "from-image",
  }).catch(() => {
    throw new Error("Foto tidak dapat dibuka. Gunakan JPG, PNG atau WebP.");
  });
  try {
    const { width, height } = image;
    if (!width || !height || width * height > MAX_IMAGE_PIXELS)
      throw new Error("Gunakan foto maksimal 32 megapiksel.");
    const pixels =
      mode === "detection"
        ? detectionPixels(image, width, height)
        : classificationPixels(image, width, height);
    return await runModel(
      mode,
      width,
      height,
      pixels,
      onStatus,
      scoreThreshold,
    );
  } finally {
    image.close();
  }
}
export function cancelBrowserAnalysis() {
  worker?.terminate();
  worker = undefined;
  for (const request of pending.values())
    request.reject(new DOMException("Dibatalkan", "AbortError"));
  pending.clear();
}

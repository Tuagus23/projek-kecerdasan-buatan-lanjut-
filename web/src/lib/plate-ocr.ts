import type { Worker, Page, PSM } from "tesseract.js";
import { analyze } from "./inference";
import {
  clampRegion,
  plateCandidates,
  type PlateCandidate,
} from "./plate-text";
import type { Box, PhotoResult, Plate, Vehicle } from "./types";

function abortable<T>(task: Promise<T>, signal: AbortSignal): Promise<T> {
  return new Promise((resolve, reject) => {
    const onAbort = () => reject(new DOMException("Dibatalkan", "AbortError"));
    signal.addEventListener("abort", onAbort, { once: true });
    if (signal.aborted) onAbort();
    task.then(
      (value) => {
        signal.removeEventListener("abort", onAbort);
        resolve(value);
      },
      (error) => {
        signal.removeEventListener("abort", onAbort);
        reject(error);
      },
    );
  });
}
function canvasFor(image: ImageBitmap, region: Box, contrast = false) {
  const width = region[2] - region[0],
    height = region[3] - region[1];
  const scale = Math.min(3, 1600 / width, 1100 / height);
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(width * scale));
  canvas.height = Math.max(1, Math.round(height * scale));
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context) throw new Error("Browser tidak dapat membaca foto ini.");
  context.fillStyle = "white";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(
    image,
    ...(region.slice(0, 2) as [number, number]),
    width,
    height,
    0,
    0,
    canvas.width,
    canvas.height,
  );
  if (contrast) {
    const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
    for (let i = 0; i < pixels.data.length; i += 4) {
      const gray =
        pixels.data[i] * 0.299 +
        pixels.data[i + 1] * 0.587 +
        pixels.data[i + 2] * 0.114;
      const value = Math.max(0, Math.min(255, (gray - 128) * 1.6 + 128));
      pixels.data[i] = value;
      pixels.data[i + 1] = value;
      pixels.data[i + 2] = value;
    }
    context.putImageData(pixels, 0, 0);
  }
  return {
    canvas,
    scaleX: canvas.width / width,
    scaleY: canvas.height / height,
  };
}
function candidatesFromPage(page: Page): PlateCandidate[] {
  return plateCandidates(
    (page.blocks ?? []).flatMap((block) =>
      block.paragraphs.flatMap((paragraph) =>
        paragraph.lines.flatMap((line) => line.words),
      ),
    ),
  );
}
function evidence(image: ImageBitmap, box: Box) {
  const crop = canvasFor(image, box).canvas;
  return crop.toDataURL("image/jpeg", 0.85);
}

export async function readPlatesInBrowser(
  file: Blob,
  options: {
    signal: AbortSignal;
    region: Box | null;
    onStatus: (message: string) => void;
  },
): Promise<PhotoResult> {
  const { onStatus } = options;
  const signal = AbortSignal.any([options.signal, AbortSignal.timeout(120000)]);
  const started = performance.now();
  const image = await createImageBitmap(file);
  let worker: Worker | undefined;
  const stop = () => {
    void worker?.terminate();
    worker = undefined;
  };
  signal.addEventListener("abort", stop, { once: true });
  try {
    signal.throwIfAborted();
    if (image.width * image.height > 32_000_000)
      throw new Error("Gunakan foto maksimal 32 megapiksel.");
    const full: Box = [0, 0, image.width, image.height];
    const region = options.region
      ? clampRegion(options.region, image.width, image.height)
      : null;
    if (region && (region[2] - region[0] < 32 || region[3] - region[1] < 12))
      throw new Error(
        "Area pelat terlalu kecil. Perlebar kotak hingga seluruh nomor terlihat.",
      );
    let objects: Vehicle[] = [];
    let detectedCount = 0;
    let inspected = 0;
    if (!region) {
      onStatus("Mendeteksi kendaraan sebelum membaca pelat…");
      const detection = await abortable(
        analyze(file, "detection", {
          onStatus: (status) =>
            onStatus(
              status === "loading"
                ? "Memuat detektor kendaraan ke browser…"
                : "Mendeteksi kendaraan…",
            ),
        }),
        signal,
      );
      detectedCount = detection.detections?.length ?? 0;
      objects = (detection.detections ?? []).slice(0, 6).map((item) => ({
        ...item,
        box: item.box.map(
          (value, index) => value * (index % 2 ? image.height : image.width),
        ) as Box,
      }));
    }
    onStatus(
      "Memuat OCR ke browser. Model hanya diunduh saat pertama digunakan…",
    );
    const { createWorker } = await import("tesseract.js");
    signal.throwIfAborted();
    const reader = await abortable(
      createWorker(
        "eng",
        1,
        {
          workerPath: `${location.origin}/runtime/ocr/worker.min.js`,
          corePath: `${location.origin}/runtime/ocr`,
          langPath: `${location.origin}/runtime/ocr`,
          cachePath: "lajur-ocr-eng-best-int-v1",
          workerBlobURL: false,
          logger: (message) => {
            if (
              !signal.aborted &&
              message.status === "loading language traineddata"
            )
              onStatus(
                `Mengunduh model OCR… ${Math.round(message.progress * 100)}%`,
              );
          },
        },
        { load_system_dawg: "0", load_freq_dawg: "0", load_number_dawg: "0" },
      ).then(async (created) => {
        if (signal.aborted) {
          await created.terminate();
          throw new DOMException("Dibatalkan", "AbortError");
        }
        return created;
      }),
      signal,
    );
    worker = reader;
    await abortable(
      reader.setParameters({
        tessedit_char_whitelist: "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ",
        user_defined_dpi: "300",
        preserve_interword_spaces: "1",
      }),
      signal,
    );
    async function read(box: Box, selected: boolean): Promise<Plate | null> {
      inspected++;
      const candidates: Array<PlateCandidate & { originalBox: Box }> = [];
      for (let pass = 0; pass < 2; pass++) {
        const prepared = canvasFor(image, box, pass === 1);
        await abortable(
          reader.setParameters({
            tessedit_pageseg_mode: (pass === 1 && selected ? "6" : "11") as PSM,
          }),
          signal,
        );
        const { data } = await abortable(
          reader.recognize(prepared.canvas, {}, { text: true, blocks: true }),
          signal,
        );
        for (const candidate of candidatesFromPage(data)) {
          const originalBox: Box = [
            candidate.box[0] / prepared.scaleX + box[0],
            candidate.box[1] / prepared.scaleY + box[1],
            candidate.box[2] / prepared.scaleX + box[0],
            candidate.box[3] / prepared.scaleY + box[1],
          ];
          candidates.push({
            ...candidate,
            originalBox: clampRegion(originalBox, image.width, image.height),
          });
        }
        if (candidates.some((candidate) => candidate.confidence >= 0.8)) break;
      }
      const candidate = candidates.sort(
        (a, b) => b.confidence - a.confidence || b.nrkb.length - a.nrkb.length,
      )[0];
      return candidate
        ? {
            nrkb: candidate.nrkb,
            raw: candidate.raw,
            valid: true,
            confidence: candidate.confidence,
            box: candidate.originalBox,
            detector_confidence: null,
            evidence: evidence(image, candidate.originalBox),
            method: "Tesseract LSTM · OCR browser, perlu tinjauan",
          }
        : null;
    }
    if (region) {
      onStatus("Membaca area pelat yang dipilih…");
      const plate = await read(region, true);
      if (plate)
        objects = [{ label: "unknown", score: null, box: region, plate }];
    } else {
      for (const [index, object] of objects.entries()) {
        onStatus(`Membaca pelat kendaraan ${index + 1}/${objects.length}…`);
        object.plate = await read(
          clampRegion(object.box!, image.width, image.height),
          false,
        );
      }
      if (!objects.some((object) => object.plate)) {
        onStatus(
          "Memeriksa teks pada foto. Kamu dapat memilih area pelat jika belum terbaca…",
        );
        const plate = await read(full, false);
        if (plate) {
          const center = [
            (plate.box![0] + plate.box![2]) / 2,
            (plate.box![1] + plate.box![3]) / 2,
          ];
          const parent = objects.find(
            (object) =>
              object.box &&
              center[0] >= object.box[0] &&
              center[0] <= object.box[2] &&
              center[1] >= object.box[1] &&
              center[1] <= object.box[3],
          );
          if (parent) parent.plate = plate;
          else
            objects.push({
              label: "unknown",
              score: null,
              box: plate.box,
              plate,
            });
        }
      }
    }
    signal.throwIfAborted();
    return {
      width: image.width,
      height: image.height,
      objects,
      latency_ms: Math.round(performance.now() - started),
      limited: detectedCount > 6,
      ocr: {
        engine: "tesseract-browser",
        scope: region ? "selected-region" : "detected-vehicles",
        inspected,
      },
    };
  } catch (error) {
    if (options.signal.aborted)
      throw new DOMException("Dibatalkan", "AbortError");
    if (signal.aborted)
      throw new Error(
        "Pembacaan pelat terlalu lama. Pilih area pelat yang lebih dekat lalu coba lagi.",
      );
    throw error instanceof Error
      ? error
      : new Error("OCR belum dapat dimuat. Periksa koneksi lalu coba lagi.");
  } finally {
    signal.removeEventListener("abort", stop);
    stop();
    image.close();
  }
}

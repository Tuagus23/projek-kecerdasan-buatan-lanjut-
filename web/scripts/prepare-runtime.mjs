import { build } from "esbuild";
import { copyFile, mkdir, readdir } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
const require = createRequire(import.meta.url);
const onnx = dirname(require.resolve("onnxruntime-web/wasm"));
await mkdir("public/runtime", { recursive: true });
for (const filename of [
  "ort-wasm-simd-threaded.mjs",
  "ort-wasm-simd-threaded.wasm",
]) {
  await copyFile(join(onnx, filename), join("public/runtime", filename));
}
await copyFile("../RESEARCH.md", "public/RESEARCH.md");
const ocr = "public/runtime/ocr";
await mkdir(ocr, { recursive: true });
const tesseract = join(dirname(require.resolve("tesseract.js")), "..");
const core = dirname(require.resolve("tesseract.js-core"));
const language = dirname(require.resolve("@tesseract.js-data/eng"));
await copyFile(
  join(tesseract, "dist/worker.min.js"),
  join(ocr, "worker.min.js"),
);
// Let Tesseract select the compatible SIMD/LSTM core for this device.
for (const filename of await readdir(core)) {
  if (/^tesseract-core.*\.wasm\.js$/.test(filename)) {
    await copyFile(join(core, filename), join(ocr, filename));
  }
}
await copyFile(
  join(language, "4.0.0_best_int/eng.traineddata.gz"),
  join(ocr, "eng.traineddata.gz"),
);
await copyFile(join(core, "LICENSE"), join(ocr, "LICENSE-Apache-2.0.txt"));
await build({
  entryPoints: ["src/lib/inference.worker.ts"],
  outfile: "public/runtime/inference.worker.js",
  bundle: true,
  format: "esm",
  platform: "browser",
  target: "es2022",
  minify: true,
});
console.log("Runtime ONNX, OCR browser, dan panduan riset siap.");

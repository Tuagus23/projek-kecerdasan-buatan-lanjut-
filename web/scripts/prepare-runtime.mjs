import { build } from "esbuild";
import { copyFile, mkdir } from "node:fs/promises";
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
await build({
  entryPoints: ["src/lib/inference.worker.ts"],
  outfile: "public/runtime/inference.worker.js",
  bundle: true,
  format: "esm",
  platform: "browser",
  target: "es2022",
  minify: true,
});
console.log("Runtime ONNX dan panduan riset siap.");

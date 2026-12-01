# OCR browser

- [Tesseract.js 7](https://github.com/naptha/tesseract.js) and [Tesseract.js-core](https://github.com/naptha/tesseract.js-core): Apache-2.0. The distributed runtime license is copied to `/runtime/ocr/LICENSE-Apache-2.0.txt` during build.
- [@tesseract.js-data/eng](https://github.com/naptha/tessdata): package metadata declares MIT; the English LSTM traineddata originates from the public Tesseract OCR traineddata family. Lajur uses the `4.0.0_best_int` distribution. These are public pretrained weights, not a model trained on Bali plates.
- `/media/contoh-pelat.png` is a synthetic text fixture created within this project. Its NRKB is fictional and its successful recognition is a functional check, not a field-accuracy benchmark.

Workers, WASM cores, and language data are served from this application. User photographs are not sent to a third-party OCR service in browser mode.

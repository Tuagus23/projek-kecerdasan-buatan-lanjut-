# Lajur: pipeline riset kendaraan dan TNKB Bali

Notebook utama sekarang memakai implementasi OOP dari awal di `lajur_oop/`, dengan seluruh definisi class ditampilkan langsung. Lihat [panduan OOP baru](docs/OOP_DARI_AWAL.md) untuk konfigurasi, format checkpoint, serta perintah validasi. Bagian CLI/API di dokumen ini menjelaskan implementasi arsip `research/` yang tetap dipakai aplikasi web.

Implementasi ini menyediakan analisis foto, baseline deteksi empat kelas kendaraan, OCR pelat, pencocokan sintetis, pelatihan detektor pelat dan CNN atribut, serta evaluasi per modul.

Baseline dapat langsung dipakai. Model khusus TNKB Bali dan atribut belum dilatih pada data Bali, karena dataset tersebut belum tersedia. Hasil pada fixture sintetis membuktikan alur program berjalan; hasil itu bukan ukuran akurasi dunia nyata.

## Menjalankan aplikasi lokal

Gunakan Python 3.11 atau lebih baru dan Node.js 24.x.

```powershell
python -m pip install -r requirements-research.txt
Set-Location web
npm ci
npm run dev
```

Di terminal kedua, dari direktori proyek:

```powershell
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Buka [Lajur lokal](http://127.0.0.1:5173). Dokumentasi REST tersedia di [OpenAPI](http://127.0.0.1:8000/docs). Antarmuka Next.js menggunakan TypeScript dan route handler `/api/*` untuk meneruskan permintaan ke FastAPI lokal port 8000 pada mode pengembangan. FastAPI tidak lagi melayani hasil build frontend.

OCR foto browser memakai Tesseract LSTM dan dapat berjalan tanpa backend Python, termasuk pada Vercel. Pencocokan sintetis pada web membaca Neon melalui API Next.js; backend Python dibutuhkan untuk EasyOCR server. CLI Python tetap memiliki VerificationService untuk riset lokal. Untuk produksi lokal, gunakan `npm run build` lalu `npm start` di `web`, dengan `RESEARCH_API_URL=http://127.0.0.1:8000` pada proses Next.js. Pada Vercel, gunakan preset Next.js, root `web`, tanpa override output `dist`. Server Python harus dihosting terpisah dan dihubungkan melalui `RESEARCH_API_URL` jika alur riset akan dipublikasikan. Tanpa variabel itu, API memberi pesan 503 yang jelas dan deteksi/klasifikasi/OCR foto browser tetap tersedia. Batas unggah foto 10 MB harus didukung oleh hosting backend. Versi backend ini ditujukan untuk localhost dan belum menyediakan autentikasi multi-pengguna.

## Alur dan sumber model

1. **Kendaraan:** SSDLite320 MobileNetV3 Large dengan bobot COCO TorchVision. Kelas bus, mobil, motor, dan truk. Ini baseline publik, belum di-fine-tune pada Bali. [TorchVision](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)
2. **Lokalisasi teks dan OCR server:** CRAFT + CRNN dari EasyOCR, dengan alfabet Inggris dan angka. Kandidat harus memenuhi sintaks NRKB lengkap. Tanpa checkpoint pelat khusus, ini lokalisasi teks umum, bukan detektor TNKB tervalidasi. [EasyOCR](https://github.com/JaidedAI/EasyOCR) Â· [Dokumentasi](https://www.jaided.ai/easyocr/documentation/)
3. **Pelat khusus:** SSDLite320 dua kelas (`background`, `plate`), dapat dilatih dari bbox TNKB. Checkpoint aktif: `artifacts/research/plate_detector.pt`.
4. **Atribut:** MobileNetV3 Small dengan head merek, model, dan warna. CLI mendukung multi-task maupun single-task. Checkpoint aktif: `artifacts/research/attributes.pt`. Skor di bawah 0,75 menghasilkan `unknown`. Ambang ini merupakan konfigurasi baseline dan perlu dikalibrasi pada validation set; softmax bukan jaminan kebenaran.
6. **Administrasi:** `AdministrativeSource` dan `VerificationService`. Sumber bawaan hanya tiga rekaman sintetis. Adapter sumber resmi harus dibuat mengikuti kontrak akses yang diperoleh secara sah. Tidak ada endpoint Samsat yang diasumsikan tersedia.

OCR foto browser menggunakan Tesseract LSTM publik dengan model, worker, dan WASM dari origin aplikasi sendiri; mode ini tidak mengirim foto ke server. Pilih area pelat bila foto penuh belum terbaca. Model bukan hasil pelatihan pada TNKB Bali. Bobot EasyOCR server diunduh ke cache EasyOCR pada penggunaan pertama. Foto mode riset dikirim ke server yang menjalankan aplikasi. Deteksi/klasifikasi browser menggunakan ONNX lokal dan tidak mengirim piksel ke backend. Ekspor ulang ONNX dengan `python export_models.py` setelah mengubah urutan kelas detektor, lalu build web secara berurutan.

## Dataset dan anotasi

Kandidat data publik awal: [INDO-ALPR, CC BY 4.0](https://data.mendeley.com/datasets/j3256db3fz/1), berisi citra TNKB Indonesia. Halaman sumber dapat dibaca, tetapi endpoint unduhan mengembalikan HTTP 403 pada sesi implementasi ini; arsipnya belum diunduh. [InaV-Dash](https://doi.org/10.3390/jimaging8110293) relevan untuk merek/model Indonesia. Periksa ketentuan dan ketersediaan data langsung dari penulis sebelum pemakaian. Dataset lokal tiga kelas yang sudah ada tidak memiliki label merek/model/warna atau bbox pelat.

Simpan gambar di `data/bali/images/`. Satu baris `annotations.jsonl` mewakili satu kendaraan. Jika satu gambar berisi beberapa kendaraan, gunakan beberapa baris dengan `path` yang sama; target deteksi pelat akan digabung per gambar. Gambar negatif boleh memiliki `plate_bbox: null`. Kotak menggunakan piksel asli `[x1,y1,x2,y2]`. Normalisasi orientasi EXIF sebelum memberi anotasi.

```json
{"path":"images/frame_001.jpg","group":"camera01_20261130_session01","vehicle_bbox":[20,30,600,450],"vehicle_type":"car","make":"Toyota","model":"Avanza","color":"white","plate_bbox":[180,320,360,380],"plate_text":"DK1234ABC","quality_flags":["day"]}
```

Contoh ini menjelaskan skema, bukan rekaman lapangan. Jangan menyalinnya sebagai label tanpa melihat gambar. Gunakan grup pada unit sumber yang cukup luas (sesi, kamera/hari, atau kendaraan yang sama), bukan random per-frame. Nama grup pada uji eksternal harus unik secara global. Tidak diperlukan nama, NIK, alamat, nomor rangka, atau identitas pemilik.

```powershell
python -m research.training prepare --annotations data/bali/annotations.jsonl --data data/bali --output data/bali/manifest.jsonl
```

Manifest menargetkan 70/15/15 dengan pembulatan berdasarkan grup. Rasio dapat menyimpang bila ukuran grup berbeda. Gambar identik berdasarkan SHA-256 menggabungkan grup sebelum split. Minimal tiga grup independen diperlukan. Grup, hash, dan path tidak boleh muncul lintas split. Manifest menyimpan hash dan menolak gambar yang berubah. File manifest yang sudah ada tidak ditimpa. Near-duplicate yang sudah diubah ukuran atau sudutnya memerlukan pengelompokan sumber oleh peneliti.

## Pelatihan dan perbandingan

```powershell
# Multi-task, satu backbone dan tiga head
python -m research.training train --task attributes --data data/bali --manifest data/bali/manifest.jsonl --output artifacts/research/runs/multitask-01 --epochs 10

# Pembanding single-task; ulangi untuk model dan color
python -m research.training train --task attributes --heads make --data data/bali --manifest data/bali/manifest.jsonl --output artifacts/research/runs/make-01 --epochs 10

# Detektor pelat
python -m research.training train --task plate --data data/bali --manifest data/bali/manifest.jsonl --output artifacts/research/runs/plate-01 --epochs 10 --batch-size 4
```

Setiap head memerlukan minimal dua kelas pada train dan label dikenal pada validation. Label kosong diabaikan dalam loss. CNN atribut memakai bobot awal ImageNet. Detektor pelat memakai backbone dan regresi box COCO dengan head klasifikasi baru. `--from-scratch` menonaktifkan transfer learning. CPU dipakai bila CUDA tidak tersedia. `--device cuda` dapat dipakai pada lingkungan yang mendukungnya.

Checkpoint terbaik dipilih berdasarkan rata-rata macro-F1 validation untuk atribut atau mAP@0.5:0.95 validation untuk pelat. `best.pt` menyimpan vocabulary, seed/config, fingerprint manifest, epoch, dan metrik validation. `history.json` menyimpan loss, metrik, dan waktu tiap epoch. Evaluasi test dijalankan terpisah agar tidak dipakai untuk pemilihan checkpoint.

```powershell
python -m research.training evaluate --data data/bali --manifest data/bali/manifest.jsonl --checkpoint artifacts/research/runs/multitask-01/best.pt --output artifacts/research/runs/multitask-01/test.json
python -m research.training evaluate --data data/bali --manifest data/bali/manifest.jsonl --checkpoint artifacts/research/runs/plate-01/best.pt --output artifacts/research/runs/plate-01/test.json
```

Deteksi memakai interpolasi AP 101 titik untuk threshold IoU 0,5 sampai 0,95. Ini bukan replikasi penuh evaluasi COCO dengan area-ranges dan maxDets. Atribut melaporkan accuracy, macro-F1, precision/recall/F1, confusion matrix, serta label ground truth yang tidak dikenal vocabulary train. Seluruh prediksi kelas pada evaluasi merupakan argmax; ambang `unknown` pada aplikasi perlu dievaluasi sebagai eksperimen tersendiri.

Aktifkan checkpoint yang telah diperiksa:

```powershell
Copy-Item artifacts/research/runs/multitask-01/best.pt artifacts/research/attributes.pt
Copy-Item artifacts/research/runs/plate-01/best.pt artifacts/research/plate_detector.pt
```

Model aktif dimuat ulang saat analisis berikutnya. Gunakan checkpoint buatan sendiri atau sumber yang dipercaya. Checkpoint internal dibaca dengan `torch.load(weights_only=True)`.

## Inferensi dan evaluasi OCR foto

```powershell
python -m research.run data/contoh.jpg --output artifacts/research/photo.json
python -m research.run data/bali/test-ocr.jsonl --kind ocr-batch --data data/bali --output artifacts/research/ocr.json
python -m research.training ocr-metrics --predictions artifacts/research/ocr.json --output artifacts/research/ocr-metrics.json
```

`ocr-batch` menggunakan `vehicle_bbox` jika ada. Evaluasinya mengukur OCR dari crop kendaraan yang diberikan, bukan end-to-end detektor kendaraan. Input evaluasi harus memiliki ground truth `plate_text`. Prediksi kosong tetap dihitung salah. CER menggunakan edit distance dibagi jumlah karakter referensi; insertion dapat membuat CER lebih dari 1.

Untuk analisis end-to-end, anotasi pasangan prediksi dengan `vehicle_detected`, `type_correct`, `plate_localized`, dan `record_correct` (boolean). Nilai hilang dilaporkan tidak tersedia. OCR exact match juga wajib benar.

Gunakan `quality_flags` seperti `night`, `rain`, `blur`, `occluded`, atau `small_plate` untuk laporan per kondisi. Untuk ablation rectification, siapkan dua kumpulan crop dengan perlakuan berbeda dan ground truth yang sama, lalu jalankan benchmark identik. Rectification belum diimplementasikan sebagai modul di versi ini. Fine-tuning recognizer OCR juga belum disediakan; baseline memakai CRNN publik EasyOCR.

## Uji eksternal

```powershell
python -m research.training prepare --annotations data/bali-external/annotations.jsonl --data data/bali-external --output data/bali-external/manifest.jsonl --external
python -m research.training evaluate --data data/bali-external --manifest data/bali-external/manifest.jsonl --split external --training-manifest data/bali/manifest.jsonl --checkpoint artifacts/research/runs/multitask-01/best.pt --output artifacts/research/external.json
```

Hash dan grup eksternal diperiksa terhadap seluruh manifest eksperimen. Split internal memerlukan fingerprint manifest yang persis sama dengan checkpoint. Uji eksternal lokasi/hari baru tetap memerlukan pengumpulan dan anotasi lapangan.

## Keputusan administrasi dan batas operasional

- Normalisasi hanya menghapus spasi/tanda pemisah dan mengubah huruf menjadi kapital. Karakter ambigu O/0, B/8, I/1 tidak diganti otomatis.
- `DK` saja tidak cukup. NRKB lengkap di luar DK diarahkan ke `REVIEW` dalam lingkup studi ini. Pemeriksaan regex merupakan pemeriksaan sintaks penelitian, bukan validasi penerbitan pelat.
- Lookup otomatis memerlukan skor kendaraan >= 0,5, detektor pelat >= 0,7, dan OCR >= 0,85. Baseline CRAFT tidak mengisi skor detektor TNKB, sehingga hasilnya memerlukan konfirmasi manusia. Skor antar model belum dikalibrasi.
- Konfirmasi manusia mengizinkan pencocokan sintetis; ketidaksesuaian atribut tetap menghasilkan `REVIEW`. Tidak ditemukan menghasilkan `NO_MATCH`, bukan dugaan pajak menunggak.
- PKB, pengesahan tahunan, dan masa berlaku STNK ditampilkan terpisah berdasarkan field sintetis. Tanggal acuan menggunakan UTC+8.
- API membatasi foto 10 MB/32 MP, antrean tiga pekerjaan aktif. Analisis foto memproses OCR pada maksimal 12 kendaraan teratas dan melaporkan pembatasan tersebut.
- Berkas unggahan berada di file sementara dan dihapus saat pekerjaan selesai/gagal. Hasil (termasuk crop bukti) hanya di RAM, kedaluwarsa setelah 30 menit dengan pembersihan setiap menit; maksimal delapan pekerjaan disimpan. Unduhan hasil yang dipilih pengguna menjadi tanggung jawab penyimpanan lokal pengguna. Terminasi proses secara paksa dapat meninggalkan file sementara sistem.
- Server default hanya mendengarkan localhost. Autentikasi, TLS, RBAC, retensi penyimpanan institusi, integrasi resmi, dan evaluasi Bali diperlukan sebelum penggunaan lintas pengguna atau operasional.

## Verifikasi implementasi

```powershell
python -m pytest -q
python scripts/verify_research.py
Set-Location web
npm run build
```

Pengujian meliputi normalisasi, confidence gate, pemisahan status administrasi, mismatch, grup/hash/path split, perubahan file, CER, AP, kontrak API, dan satu epoch training multi-task dengan roundtrip checkpoint. Script integrasi menjalankan OCR sesungguhnya pada gambar pelat sintetis. Tidak ada angka akurasi Bali yang diklaim dari pengujian tersebut.


## Refactor OOP dan diagnosis eksperimen

`research/classification.py` menyediakan `TrainingConfig`, `ClassificationDataModule`, `ClassificationTrainer`, `PredictionSet`, `ClassificationEvaluator`, `EvaluationExperiment`, dan `ModelInspector` untuk CLI arsip `experiment.py`. `AnnotatedVehicleTrainer` menangani pelatihan atribut dan detektor pelat pada implementasi arsip. Notebook utama memakai class mandiri baru dari `lajur_oop/`; checkpoint `lajur_oop_*` memiliki format terpisah dan CNN memerlukan training baru.

`research/visualization.py` memisahkan `ModelVisualizer` dan `ImageModelExplainer` dari pelatihan. Grafik PNG/SVG berasal dari prediksi aktual: audit kelas/split, learning curves, confusion matrix jumlah dan persentase, ROC/PR one-vs-rest, reliability diagram, confidence benar/salah, CI model, serta galeri kesalahan. LIME memakai 256 perturbasi pada crop input model yang sama; local R? dan seed dicatat. Penjelasan merupakan aproksimasi lokal, bukan bukti kausal.

Evaluasi menyimpan logits dan probabilitas seluruh validation/test ke CSV. Temperature positif dipilih hanya berdasarkan NLL validation dan dilaporkan pada test; argmax tetap sama. ECE memakai 10 bin, Brier multikelas memakai jumlah error kuadrat tiap kelas (0?2). Wilson CI mengasumsikan gambar independen. Bootstrap macro-F1 menggunakan 1.000 resampling gambar terstratifikasi dan berpasangan dengan seed 42; tidak mencakup variasi seed training dan korelasi sesi/sumber. Data arsip tidak memiliki metadata sumber yang lengkap. Test dipakai untuk evaluasi dan diagnosis; threshold tidak ditentukan dari test.

`OCRBenchmark` melaporkan coverage anotasi end-to-end. Nilai end-to-end tidak tersedia (`null`) jika ground truth setiap tahap belum ada. Metrik deteksi menyertakan precision/recall/F1 pada score 0,5 dan IoU 0,5 di samping AP; IoU matching satu-ke-satu menghitung duplikat dan kelas salah sebagai false positive.

Implementasi arsip memiliki TensorBoard loss, metrik, graph aktual, dan histogram bobot. Implementasi notebook baru mencatat loss/accuracy/macro-F1 train dan validation. ONNX menerima tensor yang sudah dinormalisasi dan dapat dibuka di Netron. Notebook baru tidak mengunduh bundle kode; hanya dataset Drive yang memerlukan autentikasi. `scripts/build_oop_notebook.py`, `scripts/build_colab_notebook.py`, dan `scripts/prepare_colab_cloud.py` menghasilkan notebook mandiri yang sama. Bukti validasi lokal disimpan terpisah dari notebook utama.

Referensi implementasi: [TensorBoard PyTorch](https://docs.pytorch.org/docs/stable/tensorboard.html), [Netron](https://github.com/lutzroeder/netron), [LIME image](https://lime-ml.readthedocs.io/en/latest/lime.html#module-lime.lime_image), [metrik scikit-learn](https://scikit-learn.org/stable/modules/model_evaluation.html). Pilihan alat mempertimbangkan [artikel yang diberikan pengguna](https://machinelearningmastery.com/5-tools-visualizing-machine-learning-models/).

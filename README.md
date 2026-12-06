# Klasifikasi kendaraan v2

## Notebook OOP dari awal

`Lajur_Riset_Lengkap_Colab.ipynb` kini dibangun dari implementasi baru di `lajur_oop/`. Semua class tampil langsung di notebook tanpa bundle kode lama. Alurnya memisahkan konfigurasi, dataset, model, training, evaluasi, deteksi, dan OCR foto. Fitur riset atribut serta detektor pelat tetap tersedia dengan anotasi Bali. Buka [Colab proyek](https://colab.research.google.com/drive/1y2HmnfaO_PIJMOzWMd7R3dJACA4fI9U4?usp=sharing) dan ikuti [panduan OOP](docs/OOP_DARI_AWAL.md).

Bawaan notebook melakukan training baru; checkpoint lama tidak cocok dengan CNN baru. Bangun notebook dengan `python scripts/build_oop_notebook.py`, uji class dengan `python -m pytest tests/test_oop_workflow.py -q`, dan jalankan validasi lokal 90 foto/satu epoch dengan `python scripts/validate_oop_notebook.py --extras`.

## Ruang riset TNKB Bali

Lajur kini memiliki alur foto dengan OCR NRKB, pencocokan administrasi sintetis, serta perangkat pelatihan/evaluasi detektor pelat dan CNN atribut single/multi-task. Deteksi kendaraan mendukung bus, mobil, motor, dan truk; pengklasifikasi arsip tetap tiga kelas.

Frontend menggunakan Next.js App Router dan TypeScript, dengan komponen Animate UI serta ONNX Runtime Web. Jalankan `python -m pip install -r requirements-research.txt` dan `python -m uvicorn api:app --host 127.0.0.1 --port 8000` dari root proyek. Di terminal kedua, masuk ke `web`, jalankan `npm ci` lalu `npm run dev`. Buka [aplikasi lokal](http://127.0.0.1:5173). Lihat [panduan riset](RESEARCH.md) untuk anotasi, pelatihan, evaluasi, sumber baseline, serta batas implementasi.

Model khusus Bali, merek/model/warna, dan integrasi pemerintah belum tersedia. UI menampilkan ketersediaan checkpoint dan memberi label eksplisit untuk data sintetis. **OCR foto kini berjalan langsung di browser dengan Tesseract LSTM**, sehingga dapat dipakai di Vercel tanpa backend Python. Pilih tab OCR pelat, unggah foto, lalu jalankan analisis; gunakan Pilih area pelat jika nomor kecil atau latarnya ramai. Deteksi kendaraan dan klasifikasi juga berjalan di browser. **Pencocokan sintetis membaca Neon langsung melalui API Next.js**; EasyOCR server tetap memerlukan backend Python terpisah. Lihat [koneksi Neon](docs/NEON_DATABASE.md) untuk skema, migrasi, dan konfigurasi lokal.

Demo mendeteksi bus, mobil, motor, dan truk dalam foto. Eksperimennya membandingkan CNN dari notebook lama dengan MobileNetV3 Small berbobot awal ImageNet untuk klasifikasi satu kendaraan dalam tiga kelas arsip.

Confusion matrix di notebook lama mencatat 378 prediksi benar dari 400 gambar (94,5%). Sel pembagian data mencatat 399 gambar test. Pakai hasil dari `compare` untuk menilai kedua model pada pembagian data v2.

## Demo web

Demo di folder `web/` menjalankan detektor dan model klasifikasi melalui ONNX Runtime Web. Unggah foto atau jalankan contoh yang tersedia. Pemrosesan piksel berjalan di browser, sementara model diunduh saat pertama kali diperlukan. [Buka demo Lajur](https://projek-kecerdasan-buatan-lanjut.vercel.app/)

```sh
cd web
npm ci
npm run dev
```

Gunakan Node.js 24.x, sama dengan runtime Vercel yang dipatok di `package.json`. `npm run typecheck` memeriksa seluruh TypeScript. Untuk build produksi lokal, jalankan `npm run build` lalu `npm start`; bila backend lokal diperlukan pada mode produksi, atur `RESEARCH_API_URL=http://127.0.0.1:8000` pada proses Next.js.

Untuk Vercel, gunakan root `web`, preset **Next.js**, perintah `npm run build`, dan output directory bawaan (kosongkan override `dist`). Atur `RESEARCH_API_URL` ke alamat backend riset bila sudah dihosting. Jangan arahkan deployment publik ke localhost. Model ONNX tetap menjadi aset publik; worker dan berkas WASM disiapkan otomatis oleh skrip `prebuild`.

Halaman publik menyediakan canonical, metadata, JSON-LD `WebSite`/`SoftwareApplication`, `/robots.txt`, `/sitemap.xml`, `/llms.txt`, dan versi Markdown `/index.md`. Ringkasan migrasi, motion, dan verifikasi ada di [catatan rework](docs/UI_REWORK.md).

- Detektor adalah ekspor SSDLite320 MobileNetV3 Large dengan bobot COCO V1 TorchVision. [Model TorchVision](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html) Â· [Ketentuan COCO](https://cocodataset.org/dataset/termsofuse.htm)
- Pengklasifikasi adalah MobileNetV3 Small dari eksperimen arsip proyek ini dengan bobot awal ImageNet. Keduanya dapat diekspor ulang dengan `python -m pip install onnx` lalu `python export_models.py` dari root proyek. Ekspor klasifikasi memerlukan checkpoint eksperimen di `artifacts/balanced_archive/`. [Ketentuan bobot TorchVision](https://github.com/pytorch/vision#pre-trained-model-license)
- Foto contoh oleh Nugroho Adie, dikecilkan dan dikonversi ke WebP. [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Traffic_in_the_street_of_Casablanca,_Jakarta;_November_2011.jpg) Â· [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)

## Demo Streamlit

Gunakan Python 3.11 atau lebih baru. Jalankan dari folder ini.

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

- **Deteksi kendaraan** membuka mode bawaan. Unggah foto jalan untuk melihat kotak, kelas, dan skor tiap kendaraan. Detektor SSDLite memakai bobot COCO dan menampilkan deteksi bus, mobil, motor, atau truk dengan skor minimal 50%. Bobot diunduh saat pertama kali dipakai. [Dokumentasi TorchVision](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)
- **Klasifikasi satu kendaraan** memakai checkpoint di `artifacts/` atau `data/legacy/model_best.pth` jika tersedia. Unggah foto atau potongan yang berfokus pada satu kendaraan. Skor yang tampil berasal dari softmax tiga kelas.

Untuk memakai checkpoint dari lokasi lain, atur `$env:VEHICLE_CHECKPOINT` ke path file sebelum membuka demo. Pengaturan ini membuka mode klasifikasi secara bawaan. Gunakan checkpoint yang sumbernya kamu kenal.

## Jalankan eksperimen

Dataset berada di subfolder `Data Awal` dengan kelas `bus`, `car`, dan `motorbike`. Untuk menjalankan dari salinan lokal, tempatkan folder tersebut di `data/Data Awal` atau gunakan `--data` dengan path lain.

Di Colab, buka `DL_Klasifikasi_kendaraan_v2.ipynb`. Sambungkan Drive dan atur lokasi proyek di sel konfigurasi. Dataset bisa dibaca dari `/content/drive/MyDrive/Data DL/Data Awal` jika folder `Data DL` ada di My Drive.

```powershell
$dataset = "data/Data Awal"
python experiment.py prepare --data $dataset
python experiment.py train --data $dataset --model cnn
python experiment.py train --data $dataset --model mobilenet_v3_small
python experiment.py compare --data $dataset
```

`prepare` mencatat setiap gambar dan SHA-256 dalam `artifacts/manifest.csv`. Pembagian per kelas menargetkan 80/10/10. File korup dan gambar berisi byte identik dilaporkan saat pemindaian. Folder dataset bisa berisi foto buram yang tetap valid. Manifest yang sudah dibuat dilindungi dari perubahan saat `prepare` dijalankan ulang.

Jika foto dari satu video atau sesi pemotretan tersebar di beberapa file, buat CSV dengan kolom `path,group`, misalnya `motorbike/frame_001.jpg,video_01`. Tambahkan `--groups groups.csv` saat membuat manifest supaya satu grup utuh masuk ke split yang sama. Nama grup bisa dipakai lintas kelas. Pemeriksaan SHA-256 menemukan file yang byte-nya identik. Untuk foto dari video atau duplikat yang sudah diubah ukurannya, isi kolom grup berdasarkan sumber.

Kedua model memakai augmentasi saat pelatihan dan memilih checkpoint berdasarkan macro-F1 validasi. MobileNet mengunduh bobot ImageNet pada pelatihan pertama. Kamu bisa mencoba `--class-weighted` untuk menguji dampak penyeimbangan kelas. Jalankan percobaan alternatif dengan `--output` ke folder tersendiri. Jumlah epoch dan seed bisa diatur lewat CLI. Latih dengan GPU bila tersedia.

`compare` menghasilkan `artifacts/evaluation/comparison.json` dan CSV prediksi salah untuk tiap model. Laporan berisi accuracy, macro-F1, precision, recall, F1, dan confusion matrix. Pengukuran latensi CPU mencakup forward pass satu gambar yang sudah diproses. Tambahkan `--external-data "data/Test Baru"` untuk menguji foto dari sumber baru yang memakai struktur tiga kelas yang sama. Program akan menolak set eksternal yang punya file identik dengan dataset utama.

### Pakai arsip yang sudah diunduh

Jika memiliki `dataset_balanced.zip`, ekstrak arsip tersebut ke `data/dataset_balanced`. Arsip ini memiliki 4.500 gambar, termasuk 500 file turunan bus bernama `aug_<nomor>_*`. Gunakan `--exclude-generated` saat membuat manifest arsip supaya file turunan ini tersaring sebelum pembagian data.

```powershell
$dataset = "data/dataset_balanced"
$hasil = "artifacts/balanced_archive"
$manifest = Join-Path $hasil "manifest.csv"
python experiment.py prepare --data $dataset --manifest $manifest --exclude-generated
python experiment.py train --data $dataset --manifest $manifest --output $hasil --model cnn
python experiment.py train --data $dataset --manifest $manifest --output $hasil --model mobilenet_v3_small
python experiment.py compare --data $dataset --manifest $manifest --checkpoints $hasil --output "$hasil/evaluation"
```

## Hasil pada arsip Drive

Setelah 500 foto turunan bus dan satu duplikat mobil dikeluarkan, manifest berisi 3.999 foto. Pembagiannya 3.199 train, 400 validation, dan 400 test. Masing-masing model dilatih satu epoch di CPU dengan seed 42. CNN dilatih dari awal, sementara MobileNet menggunakan bobot awal ImageNet.

| Model | Prediksi benar | Akurasi test | Macro-F1 test | Median forward CPU |
| --- | ---: | ---: | ---: | ---: |
| CNN | 313 dari 400 | 78,25% | 0,776 | 20,15 ms |
| MobileNetV3 Small pretrained | 397 dari 400 | 99,25% | 0,992 | 12,58 ms |

Hasil klasifikasi ini berlaku untuk split arsip yang tercatat di `artifacts/balanced_archive/manifest.csv`. Jalankan perintah evaluasi di atas untuk menghasilkan recall tiap kelas, confusion matrix, dan daftar foto yang salah di `artifacts/balanced_archive/evaluation/`.

## Uji coba dengan foto dari Drive

Pengujian awal memakai 90 foto dari `Data Awal` dengan 30 foto per kelas. Kedua model dilatih selama lima epoch pada split 72 train, 9 validation, dan 9 test. Checkpoint terbaik masing-masing terpilih pada epoch kedua.

| Model | Prediksi benar | Macro-F1 test |
| --- | ---: | ---: |
| CNN | 3 dari 9 | 0,267 |
| MobileNetV3 Small pretrained | 8 dari 9 | 0,886 |

Jumlah gambar test ini cukup untuk memeriksa bahwa alur klasifikasi berjalan. Ukur performa dengan pembagian data yang lebih besar sebelum membandingkannya dengan hasil notebook lama. Hasil uji coba tersimpan di `artifacts/drive_subset/evaluation/comparison.json`. Kedua model uji coba bisa dipilih di demo saat checkpoint-nya tersedia.


### Notebook OOP dan visualisasi

Notebook `Lajur_Riset_Lengkap_Colab.ipynb` menggunakan implementasi mandiri `lajur_oop/` yang dijelaskan dalam [panduan OOP](docs/OOP_DARI_AWAL.md). Laporan mencakup ROC/PR, confusion matrix ternormalisasi, calibration/ECE/Brier/NLL, CI 95%, paired bootstrap, CSV probabilitas, LIME, TensorBoard dan ekspor ONNX untuk Netron. CLI arsip `experiment.py` tetap memakai `research/`. Instal dependensi melalui `python -m pip install -r requirements-research.txt`. Detail protokol dan keterbatasan ada di `RESEARCH.md`.

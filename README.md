# Klasifikasi kendaraan v2

Demo mendeteksi bus, mobil, dan motor dalam foto. Eksperimennya membandingkan CNN dari notebook lama dengan MobileNetV3 Small berbobot awal ImageNet untuk klasifikasi satu kendaraan.

Confusion matrix di notebook lama mencatat 378 prediksi benar dari 400 gambar (94,5%). Sel pembagian data mencatat 399 gambar test. Pakai hasil dari `compare` untuk menilai kedua model pada pembagian data v2.

## Demo web

Demo di folder `web/` menjalankan detektor dan model klasifikasi melalui ONNX Runtime Web. Unggah foto atau jalankan contoh yang tersedia. Pemrosesan piksel berjalan di browser, sementara model diunduh saat pertama kali diperlukan. [Buka demo Lajur](https://projek-kecerdasan-buatan-lanjut.vercel.app/)

```sh
cd web
npm ci
npm run dev
```

Untuk Vercel, gunakan root `web`, preset Vite, `npm run build`, dan output `dist`.

- Detektor adalah ekspor SSDLite320 MobileNetV3 Large dengan bobot COCO V1 TorchVision. [Model TorchVision](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html) · [Ketentuan COCO](https://cocodataset.org/dataset/termsofuse.htm)
- Pengklasifikasi adalah MobileNetV3 Small dari eksperimen arsip proyek ini dengan bobot awal ImageNet. Keduanya dapat diekspor ulang dengan `python -m pip install onnx` lalu `python export_models.py` dari root proyek. Ekspor klasifikasi memerlukan checkpoint eksperimen di `artifacts/balanced_archive/`. [Ketentuan bobot TorchVision](https://github.com/pytorch/vision#pre-trained-model-license)
- Foto contoh oleh Nugroho Adie, dikecilkan dan dikonversi ke WebP. [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Traffic_in_the_street_of_Casablanca,_Jakarta;_November_2011.jpg) · [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)

## Demo Streamlit

Gunakan Python 3.11 atau lebih baru. Jalankan dari folder ini.

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

- **Deteksi kendaraan** membuka mode bawaan. Unggah foto jalan untuk melihat kotak, kelas, dan skor tiap kendaraan. Detektor SSDLite memakai bobot COCO dan menampilkan deteksi bus, mobil, atau motor dengan skor minimal 50%. Bobot diunduh saat pertama kali dipakai. [Dokumentasi TorchVision](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)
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

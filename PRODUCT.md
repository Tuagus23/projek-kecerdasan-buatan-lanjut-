# Produk

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js App Router, React, TypeScript ketat, Animate UI, Motion, ONNX Runtime Web, dan Neon Postgres. Next.js di Vercel melayani pencocokan sintetis melalui koneksi database di server; backend FastAPI tetap melayani EasyOCR dan video secara terpisah.

## Pengguna dan tujuan

Pengguna melakukan riset rutin: analisis foto/video, pemeriksaan bacaan pelat, dan penyiapan eksperimen. Unggah, metode, analisis, bukti citra, dan hasil harus mudah ditelusuri. Animasi ringan, cepat, dan halus merupakan preferensi pengguna.

Antarmuka utama juga melayani pengguna umum. Membaca nomor pelat dan mencari kendaraan sama pentingnya. Dahulukan kata yang mudah dipahami; tempatkan singkatan, nama model, dan pengaturan pengembang di detail yang bisa dibuka. Form pencocokan tetap meminta pemeriksaan dan konfirmasi pengguna serta menjelaskan bahwa sumbernya data buatan.

## Kemampuan dan batasan

- Deteksi menampilkan letak bus, mobil, motor, dan truk di foto jalan.
- Klasifikasi memberi satu label untuk foto yang berfokus pada satu kendaraan.
- Mode deteksi, klasifikasi, dan OCR foto browser memproses piksel di perangkat. OCR foto memakai Tesseract LSTM dengan area otomatis atau pilihan pengguna. Mode EasyOCR server dan video mengirim berkas ke backend Python untuk OCR dan pelacakan.
- Hasil 99,25% pada README berasal dari uji model klasifikasi pada 400 foto arsip. Angka itu berlaku untuk eksperimen klasifikasi tersebut.

## Prinsip

- Letakkan unggah foto dan hasil analisis pada layar utama.
- Terangkan kapan pengguna perlu memilih deteksi atau klasifikasi.
- Kaitkan setiap kotak deteksi pada foto dengan satu baris hasil yang terbaca.
- Gunakan rute terpisah untuk foto, video, eksperimen, dan panduan, dengan navigasi keyboard serta keadaan proses yang jelas.
- Jalankan analisis setelah tindakan eksplisit; tunjukkan kapan berkas akan dikirim ke server.

## Perluasan riset yang disetujui

Seluruh cakupan riset menjadi arah pengembangan, termasuk pelatihan dan video. Dataset Bali beranotasi belum dimiliki pengguna; tahap ini menyediakan baseline publik dan perangkat pelatihan/evaluasi. CNN atribut dan detektor TNKB khusus menampilkan status belum dilatih sebelum checkpoint tersedia. Pencocokan NRKB memakai sumber sintetis dan selalu dibedakan dari sumber pemerintah.

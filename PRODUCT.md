# Produk

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Vite dan ONNX Runtime Web untuk menjalankan model di browser. Web dipublikasikan dari repositori proyek ke Vercel.

## Pengguna dan tujuan

Pengunjung demo bisa langsung mengunggah foto dan melihat kendaraan yang dikenali. Demo unggah merupakan prioritas yang dipilih pengguna. Hasil eksperimen bisa dibaca di repositori.

## Kemampuan dan batasan

- Deteksi menampilkan letak bus, mobil, motor, dan truk di foto jalan.
- Klasifikasi memberi satu label untuk foto yang berfokus pada satu kendaraan.
- Mode deteksi/klasifikasi browser memproses piksel di browser. Mode riset mengirim foto/video ke backend Python lokal untuk OCR dan pelacakan.
- Hasil 99,25% pada README berasal dari uji model klasifikasi pada 400 foto arsip. Angka itu berlaku untuk eksperimen klasifikasi tersebut.

## Prinsip

- Letakkan unggah foto dan hasil analisis pada layar utama.
- Terangkan kapan pengguna perlu memilih deteksi atau klasifikasi.
- Kaitkan setiap kotak deteksi pada foto dengan satu baris hasil yang terbaca.

## Perluasan riset yang disetujui

Seluruh cakupan riset menjadi arah pengembangan, termasuk pelatihan dan video. Dataset Bali beranotasi belum dimiliki pengguna; tahap ini menyediakan baseline publik dan perangkat pelatihan/evaluasi. CNN atribut dan detektor TNKB khusus menampilkan status belum dilatih sebelum checkpoint tersedia. Pencocokan NRKB memakai sumber sintetis dan selalu dibedakan dari sumber pemerintah.

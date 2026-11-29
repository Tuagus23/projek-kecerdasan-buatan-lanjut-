# Produk

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Vite dan ONNX Runtime Web untuk menjalankan model di browser. Web dipublikasikan dari repositori proyek ke Vercel.

## Pengguna dan tujuan

Pengunjung demo bisa langsung mengunggah foto dan melihat kendaraan yang dikenali. Demo unggah merupakan prioritas yang dipilih pengguna. Hasil eksperimen bisa dibaca di repositori.

## Kemampuan dan batasan

- Deteksi menampilkan letak bus, mobil, dan motor di foto jalan.
- Klasifikasi memberi satu label untuk foto yang berfokus pada satu kendaraan.
- Foto pengunjung diproses di browser. Model yang dipakai demo diunduh oleh browser.
- Hasil 99,25% pada README berasal dari uji model klasifikasi pada 400 foto arsip. Angka itu berlaku untuk eksperimen klasifikasi tersebut.

## Prinsip

- Letakkan unggah foto dan hasil analisis pada layar utama.
- Terangkan kapan pengguna perlu memilih deteksi atau klasifikasi.
- Kaitkan setiap kotak deteksi pada foto dengan satu baris hasil yang terbaca.

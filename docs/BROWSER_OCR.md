# Perbaikan pembacaan pelat di Vercel

## Penyebab

Deployment Vercel sebelumnya tidak menghubungkan `RESEARCH_API_URL`. `/api/health` mengembalikan HTTP 503 dengan pesan server riset belum terhubung. Tab OCR mengandalkan backend Python sehingga foto tidak pernah mencapai EasyOCR. Model ONNX browser sebelumnya hanya mendeteksi jenis kendaraan, bukan membaca huruf pelat.

## Perubahan

OCR foto kini menggunakan Tesseract LSTM di worker browser. Worker, core WASM kompatibel perangkat, dan model English LSTM dimuat dari origin aplikasi sendiri. Model hanya dimuat saat analisis dijalankan; foto tidak dikirim ke API analisis atau layanan OCR pihak ketiga.

Untuk foto penuh, detektor kendaraan ONNX memilih maksimum enam kendaraan untuk dibaca. Jika belum ada kandidat, teks foto penuh diperiksa. Untuk area yang dipilih pengguna, deteksi kendaraan dilewati dan hanya potongan tersebut dibaca. Jenis kendaraan tetap tidak diketahui bila yang dianalisis hanya area pelat.

Pemilihan area mendukung pointer maupun empat batas numerik untuk keyboard. Crop dibatasi pada ukuran gambar aktual, diperbesar secara terbatas, dan OCR mencoba citra awal serta peningkatan kontras. Hasil menyertakan bacaan mentah, skor, koordinat, dan potongan bukti. Export JSON mencatat motor OCR serta area analisis.

Parser menggabungkan kata berdasarkan kedekatan posisi, mendukung baris seri huruf di bawah kode wilayah/angka, dan menolak bacaan yang belum memenuhi format lengkap. Tidak ada penggantian otomatis O/0, I/1, atau B/8. Konfirmasi manusia tetap diperlukan. Format yang cocok tidak membuktikan keaslian atau status kendaraan.

Pindah sumber, area, atau metode menghapus hasil lama; pembatalan menghentikan pekerjaan OCR yang sudah aktif. Mode server EasyOCR tetap tersedia jika backend terhubung. Video tetap memakai backend riset. Pencocokan sintetis pada web kini memakai Neon melalui API Next.js; lihat NEON_DATABASE.md.

## Verifikasi dan batas

`npm run test:ocr` menguji normalisasi karakter ambigu, urutan/kedekatan kata, plat dua baris, pemisahan tanggal/teks jauh, confidence minimum, deduplikasi, dan batas crop. `npm run typecheck` serta build Next.js memeriksa integrasi.

Browser dengan backend tidak terhubung berhasil membaca fixture sintetis DK 1234 ABC, menunjukkan bukti dan skor, mengosongkan hasil saat area kosong dipilih, serta membaca ulang area yang diatur melalui keyboard. Kontrol ponsel diperiksa pada viewport 390×844 tanpa overflow horizontal.

Unggahan fixture dua baris DK 4826 RZ berhasil dibaca setelah area pelat dipilih. Ekspor JSON memuat `ocr_mode: browser`, area `[280, 385, 740, 623]`, bacaan mentah, koordinat teks, dan potongan bukti. Pembacaan foto penuh fixture ini belum berhasil; pemilihan area memang diperlukan pada kasus tersebut. Tombol pembatalan juga menghasilkan keadaan dibatalkan tanpa memunculkan bacaan lama.

Belum ada klaim akurasi pada pelat Bali nyata. Foto buram, silau, miring, tertutup, atau huruf terlalu kecil tetap dapat gagal. Pemilihan area bukan pengganti detektor TNKB terlatih maupun rectification perspektif. Foto nyata yang gagal perlu diuji dengan ground truth untuk menentukan perbaikan model berikutnya.

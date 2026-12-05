# Lajur — ruang riset kendaraan

Lajur membantu peneliti mendeteksi kendaraan dalam foto, menelusuri kendaraan dalam video, dan meninjau bukti bacaan pelat nomor. Sumber proyek: https://github.com/Tuagus23/projek-kecerdasan-buatan-lanjut-.

## Analisis foto
Unggah foto terlebih dahulu, lalu pilih Cari kendaraan untuk menemukan bus, mobil, motor, dan truk dalam foto. Pilih Foto satu kendaraan untuk memperkirakan jenis bus, mobil, atau motor pada foto yang berfokus pada satu kendaraan. Gunakan JPG, PNG, atau WebP maksimal 10 MB dan 32 megapiksel. Model ONNX diunduh pada penggunaan pertama. Foto mode browser diproses di perangkat pengguna.

Batas skor minimum pada Cari kendaraan dapat diatur dari 10% sampai 90% (bawaan 50%). Setelah analisis, perubahan batas langsung memperbarui kotak dan daftar hasil tanpa menjalankan model ulang. Batas rendah dapat menambah prediksi salah atau kotak berulang. Ekspor JSON mencatat batas yang dipakai dan hanya menyertakan hasil yang ditampilkan.

## OCR dan video
Setelah deteksi, tekan Baca pelat dari foto ini untuk melanjutkan dengan foto yang sama. Atau unggah foto, pilih metode Baca nomor pelat, lalu jalankan pembacaan. Pengaturan pembacaan bawaan memakai Tesseract LSTM di browser. Foto tetap di perangkat; model dimuat dari aplikasi dan disimpan pada cache browser. Pilih area pelat dengan seret kotak atau batas numerik bila perlu. Gambar contoh pelat dibuat untuk mencoba alur aplikasi, bukan mengukur akurasi lapangan. Nama model dan pengaturan server tersedia melalui bagian Detail dan Pengaturan pembacaan.

EasyOCR server dan video memerlukan backend Python terpisah. Berkas mode server dikirim setelah analisis dijalankan. Video maksimal 100 MB dan 2 menit, dengan 0,5–2 frame sampel per detik pada antarmuka. Kotak merujuk frame sampel, bukan setiap frame.

## Pencocokan sintetis
Buka Cocokkan nomor dengan data contoh. Periksa atau koreksi nomor pelat (NRKB), centang konfirmasi, lalu tekan Cocokkan data contoh. Tersedia tiga rekaman buatan. Tidak ada koneksi pemerintah, Samsat, data pemilik atau bukti status administrasi dunia nyata.

## Navigasi
- [Foto](/)
- [Video](/video)
- [Eksperimen](/eksperimen)
- [Panduan](/panduan)
- [Protokol lengkap](/RESEARCH.md)

## Database Neon
Pencocokan membaca rekaman penelitian sintetis dari Neon melalui API Next.js. Server Python tidak diperlukan untuk pencocokan ini. Status koneksi database tampil terpisah dari server OCR/video. Foto dan riwayat pencarian tidak disimpan otomatis. Tidak ada akses data pemerintah atau identitas pemilik.

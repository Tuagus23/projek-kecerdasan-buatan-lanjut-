# Lajur — ruang riset kendaraan

Lajur membantu peneliti mendeteksi kendaraan dalam foto, menelusuri kendaraan dalam video, dan meninjau bukti bacaan pelat nomor. Sumber proyek: https://github.com/Tuagus23/projek-kecerdasan-buatan-lanjut-.

## Analisis foto
Unggah JPG, PNG atau WebP maksimal 10 MB dan 32 megapiksel, pilih metode, lalu jalankan analisis. Deteksi browser mendukung bus, mobil, motor dan truk. Klasifikasi browser mendukung satu kendaraan dalam tiga kelas: bus, mobil dan motor. Model ONNX diunduh pada penggunaan pertama. Piksel mode browser diproses di perangkat pengguna.

## OCR dan video
OCR foto tersedia langsung di browser melalui Tesseract LSTM. Pilih OCR pelat, unggah foto, lalu jalankan analisis. Foto tetap di perangkat; model OCR dimuat dari aplikasi dan disimpan pada cache browser. Pilih area pelat dengan seret kotak atau batas numerik bila perlu. Gambar contoh pelat diberi label sintetis dan hanya menguji alur program, bukan akurasi lapangan.

EasyOCR server dan video memerlukan backend Python terpisah. Berkas mode server dikirim setelah analisis dijalankan. Video maksimal 100 MB dan 2 menit, dengan 0,5–2 frame sampel per detik pada antarmuka. Kotak merujuk frame sampel, bukan setiap frame.

## Pencocokan sintetis
Periksa atau koreksi NRKB lengkap, centang konfirmasi, lalu cocokkan. Rekaman adalah data buatan. Tidak ada koneksi pemerintah, Samsat, data pemilik atau bukti status administrasi dunia nyata.

## Navigasi
- [Foto](/)
- [Video](/video)
- [Eksperimen](/eksperimen)
- [Panduan](/panduan)
- [Protokol lengkap](/RESEARCH.md)

## Database Neon
Pencocokan membaca rekaman penelitian sintetis dari Neon melalui API Next.js. Server Python tidak diperlukan untuk pencocokan ini. Status koneksi database tampil terpisah dari server OCR/video. Foto dan riwayat pencarian tidak disimpan otomatis. Tidak ada akses data pemerintah atau identitas pemilik.

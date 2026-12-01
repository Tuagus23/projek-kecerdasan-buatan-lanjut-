# Koneksi Neon untuk Lajur

Proyek Neon yang terhubung ke Vercel: **kecerdasan_manual** (`dry-cherry-65972075`), region US East. Target ini dikonfirmasi dari metadata storage Vercel `store_dW9nQjAxqAihogsC`. Koneksi aplikasi memakai `DATABASE_URL` yang sudah disediakan integrasi Vercel melalui driver HTTP `@neondatabase/serverless`. URL dan password hanya dibaca pada server Next.js; tidak dimasukkan ke komponen client atau log.

## Cakupan

- `POST /api/verify` membaca `lajur.vehicle_records` langsung dari Neon. Pencocokan tidak lagi bergantung pada backend Python.
- `GET /api/database/health` memeriksa tabel yang benar-benar dipakai aplikasi, lalu mengembalikan status, provider, sumber sintetis, dan jumlah rekaman. Tidak mengembalikan kredensial atau daftar kendaraan.
- UI menampilkan status Neon terpisah dari koneksi server OCR/video. Tabel modul di halaman eksperimen memakai status database aktual.
- Tidak ada penyimpanan otomatis foto, potongan pelat, atau riwayat pencarian dari perubahan ini. Database berisi rekaman sintetis untuk alur pencocokan yang sudah ada.

## Skema dan migrasi

Skema `lajur` memisahkan tabel aplikasi dari tabel lain. `lajur.vehicle_records` memiliki primary key NRKB, jenis kendaraan, merek, model, warna, tiga tanggal administrasi yang terpisah, penanda sumber sintetis, dan waktu pembuatan. Constraint membatasi sumber ke `synthetic` dan format NRKB ke lingkup DK. Tidak ada identitas pemilik atau data pemerintah.

Migrasi diuji pada branch `lajur-development` (`br-restless-sound-bcpbx2iq`), yang dibuat dari `main`, lalu diterapkan ke branch produksi `main` (`br-sweet-scene-bcsiqr8z`). Branch development dipertahankan untuk pengembangan berikutnya. Tabel Neon Auth yang sudah ada tidak diubah. Migrasi menambahkan tiga rekaman fiktif: DK1234ABC, DK5678XYZ, dan DK9012BUS.

Ada proyek lain bernama **kecerdasan manual** (`purple-star-51873554`) di Singapore. Pemeriksaan awal sempat menambahkan tabel dan tiga seed sintetis yang sama pada branch `vercel-dev` dan `production` proyek tersebut. Proyek itu bukan target koneksi produksi Vercel; kredensial dan koneksi yang sudah ada tidak diganti. Skema tambahan tersebut dicatat di sini dan tidak dihapus secara otomatis.

Kode migrasi yang dapat dijalankan ulang ada di `web/scripts/migrate-db.mjs`. Migrasi memakai transaksi dan advisory lock, menolak benturan nama dengan tabel yang tidak memiliki marker Lajur, serta memakai `ON CONFLICT DO NOTHING` agar perubahan pada rekaman lama tidak ditimpa. Migrasi tidak dijalankan otomatis saat build maupun melalui endpoint publik.

Untuk lingkungan lokal atau branch baru:

1. Salin `web/.env.example` ke `web/.env.local` dan isi URL Neon yang sesuai. Jangan commit file tersebut.
2. Gunakan `DATABASE_URL` pooled untuk aplikasi, serta `DATABASE_URL_UNPOOLED` untuk migrasi bila tersedia.
3. Dari `web`, jalankan `npm run db:migrate`, kemudian `npm run dev`.

## Validasi

Pencocokan memerlukan NRKB lengkap dan konfirmasi boolean dari pengguna. Nomor yang belum valid, belum dikonfirmasi, atau di luar DK tidak menyebabkan lookup database. Query memakai parameter, bukan menggabungkan input ke SQL. Kegagalan database menghasilkan 503 dan tidak diperlakukan sebagai kendaraan tidak ditemukan.

Tanggal menggunakan hari di Bali (Asia/Makassar). PKB tahunan, pengesahan tahunan, dan STNK dihitung secara terpisah. Semua hasil tetap bertanda `NEON_SYNTHETIC_DATABASE` dan `official: false`.

`npm run test:database` memeriksa bentuk input, konfirmasi, format pelat, sumber hasil, mismatch atribut, batas tanggal Bali, pemisahan status administrasi, dan kegagalan database. Tes OCR tetap tersedia melalui `npm run test:ocr`.

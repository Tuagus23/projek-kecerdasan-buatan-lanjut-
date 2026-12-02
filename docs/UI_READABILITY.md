# Keterbacaan Lajur untuk pengguna umum

Pengguna meminta penyempurnaan ringan, dengan pembacaan pelat dan pengenalan kendaraan sama pentingnya. Identitas Manrope, putih, kobalt, dan anotasi amber dipertahankan.

- Pilihan utama memakai “Cari kendaraan”, “Baca nomor pelat”, dan “Foto satu kendaraan”. Tombol menjelaskan pemeriksaan yang akan dijalankan.
- Penjelasan utama 15px, metode dan hasil 14px, bantuan sekunder 13px. Ukuran yang sama dipertahankan pada layar ponsel untuk instruksi inti.
- Pengaturan tempat pemrosesan, nama model, serta panduan pengembang memakai disclosure native yang dapat dibuka melalui keyboard. Animasi Animate UI yang sudah ada tetap ringan, tempo 0.85; tidak ada animasi masuk baru.
- Status foto tidak mengikuti kegagalan server video. Koneksi data contoh tetap berasal dari health check database aktual.
- Pencocokan berurutan: nomor pelat, nomor contoh opsional, checkbox konfirmasi wajib, tombol pencocokan, hasil. “Data buatan” tetap dekat dengan tindakan. Nama atribut yang berbeda diterjemahkan ke bahasa Indonesia.
- Pesan kosong dan gagal menjelaskan tindakan berikutnya. Persentase tetap dijelaskan sebagai keyakinan model, bukan jaminan kebenaran.

Impeccable dipakai untuk klarifikasi, tipografi, serta polish; detektor mekanis tidak menemukan temuan. Audit Animate UI sebelum dan sesudah memperlihatkan fakta yang sama: fade hasil memakai token dan berada di dalam ReducedMotionConfig provider; angka 450ms berada pada komponen PageTransition resmi, yang dipakai dengan efek fade. Tidak ada perubahan pada kontrak motion.

Agent Ready memeriksa homepage serta robots/sitemap/llms.txt: tidak ada penghalang pengindeksan atau masalah kritis/tinggi. Temuan Organization tidak ditambahkan karena proyek menggunakan identitas author Person dan tidak memiliki organisasi yang diberikan pengguna. Ini bukan pengukuran Core Web Vitals.

TypeScript, build produksi, enam tes OCR, dan enam tes pencocokan lulus. Pemeriksaan browser lokal pada desktop dan ponsel berhasil membaca contoh DK1234ABC, mendeteksi kendaraan pada foto lalu lintas, mengganti metode melalui keyboard, menahan submit sebelum konfirmasi, dan membuka detail panduan dengan Space. Tidak ada error console pada alur tersebut. Pemeriksaan lokal tanpa DATABASE_URL menampilkan status data contoh tidak tersedia secara jujur; koneksi produksi diverifikasi terpisah setelah deployment.

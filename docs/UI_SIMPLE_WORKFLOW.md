# Alur foto yang lebih sederhana

Halaman awal mendahulukan unggah foto, memilih pemeriksaan, lalu menjalankan analisis. Foto contoh tetap tersedia lewat tindakan terpisah. Metode awal adalah deteksi kendaraan; tidak ada berkas yang dipilih otomatis.

Hasil deteksi dan klasifikasi menyediakan tombol **Baca pelat dari foto ini**. Perpindahan metode mempertahankan foto, menghapus hasil metode sebelumnya, dan memindahkan fokus ke tab OCR. Pembacaan tetap dijalankan secara eksplisit. Contoh yang sesuai metode hanya dimuat ketika pengguna menekan **Coba foto contoh**.

Pratinjau dan hasil berdampingan di desktop dan tersusun vertikal di ponsel. Tab dapat membungkus teks tanpa memperlebar halaman. Panel hasil mengikuti isinya. Bukti pelat ditampilkan pada mode OCR; pencocokan data buatan berada dalam disclosure yang tetap bisa dibuka tanpa hasil OCR. Konfirmasi bacaan dan penanda data buatan tetap wajib.

Animate UI yang sudah terpasang menangani tombol, highlight navigasi/hasil, serta pergantian tab dan isi. Tidak ada dependency baru, animasi masuk beruntun, atau penundaan tindakan. Pengaturan reduced motion dan tempo aplikasi tetap digunakan.

## Verifikasi

- `npm run typecheck`: lolos sebelum dan sesudah perubahan.
- `npm run build`: lolos, termasuk pemeriksaan TypeScript.
- `npm run test:ocr` dan `npm run test:database`: 12 tes lolos.
- Impeccable `detect --json --scope layout` pada komponen dan stylesheet yang diubah: tidak ada temuan.
- Browser: unggah foto WebP; deteksi contoh lalu lintas; perpindahan ke OCR dengan foto tetap sama dan fokus pada tab OCR; OCR contoh membaca `DK1234ABC`; klasifikasi; navigasi tab menggunakan keyboard dan pergantian cepat; pembukaan formulir dan penanganan database offline; navigasi video, eksperimen, dan panduan.
- Layout diperiksa pada lebar 1440, 703, dan 390 piksel. Halaman tidak meluber setelah transisi ukuran selesai; tombol unggahan dan contoh memiliki tinggi minimal 44 piksel.
- Reduced motion diperiksa melalui implementasi provider, primitive, dan stylesheet; pengaturan OS tidak diubah untuk pengujian.

Layanan Python untuk video/EasyOCR tidak tersedia selama pengujian. Database lokal tidak dikonfigurasi; pencocokan sukses memerlukan konfigurasi database pada deployment. Tidak ada perubahan model, bobot, dataset, atau pekerjaan notebook yang disertakan.

# Alur foto yang lebih sederhana

Cakupan aktif sekarang hanya foto. Menu, rute `/video`, pemutar, pelacakan, unggahan video, serta bagian video di notebook Colab telah dihapus. API Python menerima `kind=photo` dan menolak video; deteksi, klasifikasi, OCR, evaluasi foto, dan pencocokan sintetis tetap tersedia.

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

Layanan Python untuk EasyOCR tidak tersedia selama pengujian UI. Database lokal tidak dikonfigurasi; pencocokan sukses memerlukan konfigurasi database pada deployment. Model dan bobot tidak diubah.

## Batas skor deteksi

Mode **Cari kendaraan** menyediakan pilihan **Batas skor minimum** 10–90%, bawaan 50%. Analisis menyimpan kandidat mulai 10%; perubahan batas kemudian menyaring hasil tersebut tanpa mengulang inferensi. Pesan hasil, kotak, baris terpilih, dan ekspor JSON mengikuti batas saat ini. Ekspor mencantumkan `detection_threshold` dan hanya menyertakan objek yang ditampilkan. OCR tetap memakai batas detektor bawaan 50%; pengaturan ini tidak mengubah klasifikasi.

Verifikasi tambahan: empat tes postprocessing (`npm run test:detection`) menguji banyak objek, batas inklusif, filter kandidat tersimpan, NMS, tensor tidak sesuai, dan input tidak valid. Keenam tes OCR serta keenam tes database tetap lolos. Build dan typecheck lolos sebelum/sesudah perubahan.

Pada foto `hujan-reda-macet-melanda.jpeg`, pengujian browser menghasilkan 0 kandidat di 50%, 9 di 20%, 36 di 10%, dan 0 di 90%, tanpa menekan analisis ulang. Ekspor pada 20% berisi sembilan objek dengan skor minimal 0,2. OCR contoh dan klasifikasi tetap berjalan; kontrol batas hanya muncul pada deteksi. Kontrol ponsel memiliki tinggi 44px dan halaman tidak meluber pada lebar 390px. Pemindaian Impeccable tidak menemukan masalah mekanis.

Jumlah kandidat tersebut bukan jumlah kendaraan benar; batas rendah dapat menampilkan salah label dan kotak berulang. Model dan bobot tidak diubah.

## Penghapusan fitur video

Web hanya memiliki halaman foto, eksperimen, dan panduan. Akses `/video` menghasilkan halaman tidak ditemukan. Status layanan opsional kini menyebut OCR server. State pemutar, frame, track, sampling, dan kontrak hasil video dibuang; unggahan serta API hanya menerima foto maksimal 10 MB. Deteksi dengan batas 20%, klasifikasi, dan OCR contoh berhasil diperiksa di browser desktop/ponsel. Build, 16 tes web, 45 tes Python, dan pemindaian Impeccable lolos.

Notebook dibangun ulang menjadi 76 sel dari sumber `lajur_oop/`, tanpa `VIDEO_UJI`, `VehicleTracker`, atau `VideoAnalyzer`. Helper IoU dipindahkan ke evaluasi deteksi foto agar AP tetap berfungsi. Pembaruan pada Drive mempertahankan ID notebook dan seluruh lima sel yang berisi output, termasuk keluaran training terbaru yang tersedia saat pembaruan. Isi hasil pembaruan diverifikasi dengan unduhan ulang dan tampilan Colab; training penuh tidak dijalankan ulang untuk perubahan ini.

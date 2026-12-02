---
name: Lajur
description: Ruang kerja riset foto, video, dan bukti pelat.
colors:
  paper: '#f5f7fb'
  sheet: '#ffffff'
  ink: '#172c47'
  muted: '#596b81'
  rule: '#dfe6ef'
  accent: '#315fe8'
  accent-hover: '#244bc1'
  accent-soft: '#edf2ff'
  stage: '#172b43'
  annotation: '#ffdc73'
  sidebar: '#ffffff'
  focus: '#315fe8'
  success: '#247555'
  danger: '#a13941'
typography:
  display:
    fontFamily: Manrope Variable, Segoe UI, sans-serif
    fontSize: 2rem
    fontWeight: 800
    lineHeight: 1.25
  body:
    fontFamily: Manrope Variable, Segoe UI, sans-serif
    fontSize: 0.9375rem
    fontWeight: 400
    lineHeight: 1.7
  numeric:
    fontFamily: IBM Plex Mono, ui-monospace, monospace
    fontSize: 0.6875rem
    fontWeight: 400
rounded:
  panel: 14px
  control: 8px
  navigation: 9px
spacing:
  panel: 20px
  grid-column: 20px
  control-gap: 12px
  section-gap: 36px
---

# Design System: Lajur

Ruang kerja inspeksi yang tenang: sidebar putih, kanvas abu kebiruan, media biru tinta, kobalt untuk tindakan, serta amber untuk anotasi kendaraan. Manrope membawa teks antarmuka; IBM Plex Mono membawa NRKB, skor, ukuran, ID, dan perintah yang aktual.

Sumber implementasi: `web/src/app/globals.css`, komponen React di `web/src/components`, dan provider Animate UI. Catatan migrasi lengkap ada di `docs/UI_REWORK.md`.

## Layout

Sidebar desktop tetap 220px (200px pada layar lebih ringkas). Konten maksimal 1500px, dengan padding horizontal 32px. Toolbar metode dan berkas berada sebelum media. Area inspeksi memakai media lentur dan hasil selebar 316px, celah 20px; hasil melekat 20px dari atas. Tinggi maksimum acuan media 480px, dengan rasio aktual dan kotak pada koordinat gambar yang sama.

Pada 1600px, panel hasil melebar 350px. Pada 1000px, navigasi menjadi horizontal dan panel hasil berhenti melekat. Pada 780px, media dan hasil serta panel identitas/eksperimen bertumpuk. Pada 560px, navigasi menggunakan ikon dan label pendek dengan nama aksesibel lengkap, kontrol sumber serta NRKB bertumpuk, dan tabel model menjadi baris yang mudah dipindai. Tabel track tetap memiliki gulir horizontal dengan petunjuk.

## Warna dan hierarki

Gunakan kobalt untuk tindakan, pilihan aktif, dan fokus. Amber menautkan nomor temuan dengan kotak kendaraan; jangan memakainya untuk tombol analisis. Keadaan server dan hasil memiliki teks, bukan hanya titik warna. Label data sintetis tetap dekat dengan tindakan pencocokan.

Permukaan utama rata dengan garis satu piksel dan sudut 14px. Hindari bayangan dekoratif, kisi blueprint, angka hias, atau hero pemasaran di ruang kerja riset. Foto aktual dan bukti menjadi pusat perhatian.

## Tipografi dan kontrol

Judul halaman 32px, bobot 800; turun menjadi 28.8px pada tablet dan 25.6px pada ponsel. Penjelasan utama 15px, teks metode dan hasil 14px, serta bantuan sekunder 13px. Nama kendaraan lebih kuat daripada metadata dan skor. Tombol aksi dan kontrol ponsel minimal 44px; focus outline 3px, offset 4px, langsung terlihat.

Satu tombol utama menjalankan analisis secara eksplisit. Unggah menyiapkan sumber dan tidak langsung mengirim piksel. Pilih baris hasil untuk mengubah kotak dan bukti kendaraan. Data administrasi tetap merupakan rekaman penelitian sintetis, dipisahkan dari observasi citra.

## Animate UI dan motion

Level ringan sesuai pengguna, tempo `0.85` melalui `AnimateUIProvider`. Button/CopyButton memberi umpan balik tekan bawaan. Highlight menautkan navigasi, metode, dan baris terpilih. Tabs menggunakan TabsHighlight dalam mode parent serta TabsContents/TabsContent. Pergantian halaman memakai komponen PageTransition resmi dengan efek fade. Hasil pencocokan menggunakan token `transition.swap`.

Konten utama tidak disembunyikan pada first paint. Tidak ada entrance berurutan atau hover scale tambahan. Skeleton statis; pulse opasitas ikon proses berjalan 1.4 detik hanya saat terlihat dan tab aktif. ReducedMotionConfig menghilangkan gerak spasial sesuai preferensi sistem; pulse menjadi 2.5 detik. Status dan progress tetap tersedia. Media dan kotak hasil tidak diberi gerak yang menyiratkan pelacakan di antara frame sampel.

## Akses dan isi

Gunakan tautan Next.js dengan `aria-current` untuk navigasi, tab keyboard dengan roving focus, nama lengkap untuk ikon, label input yang nyata, live status, serta checkbox konfirmasi wajib. Metadata dan konten panduan tersedia dari server. Canonical, sitemap, robots, llms.txt, JSON-LD serta versi Markdown membantu pembacaan halaman; jangan mengarang identitas Organization atau server MCP.

Layar foto menggunakan label “Cari kendaraan”, “Baca nomor pelat”, dan “Foto satu kendaraan”. Tempat membaca pelat serta nama model dibuka melalui disclosure native; alur utama tetap terlihat tanpa membuka pengaturan. Panduan memulai dari langkah penggunaan dan menyimpan instruksi pengembang dalam bagian terpisah. “Data buatan” menjelaskan sumber sintetis kepada pengguna umum; label itu tetap dekat formulir dan hasil pencocokan.

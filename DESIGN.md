---
name: Lajur
description: Lembar inspeksi teknis untuk riset kendaraan dan bukti pelat.
colors:
  paper: '#f3f6fa'
  sheet: '#fff'
  ink: '#192d45'
  muted: '#5a6a7d'
  rule: '#dce3ec'
  accent: '#245ee9'
  accent-hover: '#1b4cc5'
  accent-soft: '#edf3ff'
  stage: '#142437'
  annotation: '#ffdc73'
  sidebar: '#152c48'
  focus: '#245ee9'
  success: '#236848'
  danger: '#a33235'
typography:
  display:
    fontFamily: Manrope Variable, Segoe UI, sans-serif
    fontSize: 2rem
    fontWeight: 800
    lineHeight: 1.25
    letterSpacing: -0.035em
  headline:
    fontFamily: Manrope Variable, Segoe UI, sans-serif
    fontSize: 1.25rem
    fontWeight: 800
    lineHeight: 1.4
    letterSpacing: -0.02em
  title:
    fontFamily: Manrope Variable, Segoe UI, sans-serif
    fontSize: 1.0625rem
    fontWeight: 800
    lineHeight: 1.4
    letterSpacing: -0.02em
  body:
    fontFamily: Manrope Variable, Segoe UI, sans-serif
    fontSize: 1rem
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: Manrope Variable, Segoe UI, sans-serif
    fontSize: 0.875rem
    fontWeight: 650
    lineHeight: 1.6
  numeric:
    fontFamily: IBM Plex Mono, ui-monospace, monospace
    fontSize: 0.75rem
    fontWeight: 500
    lineHeight: 1.6
  plate-reading:
    fontFamily: IBM Plex Mono, ui-monospace, monospace
    fontSize: 1.35rem
    fontWeight: 500
    lineHeight: 1.5
    letterSpacing: 0.025em
  command:
    fontFamily: IBM Plex Mono, ui-monospace, monospace
    fontSize: 0.75rem
    fontWeight: 400
    lineHeight: 1.9
rounded:
  panel: 14px
  control: 8px
  navigation: 9px
  container: 10px
  index: 6px
  tag: 5px
spacing:
  narrow-panel: 18px
  panel: 22px
  wide-panel: 25px
  grid-column: 20px
  control-gap: 12px
  section-gap: 36px
components:
  button-primary:
    backgroundColor: '{colors.accent}'
    textColor: '{colors.sheet}'
    rounded: '{rounded.control}'
    padding: 10px 17px
    height: 46px
  button-primary-hover:
    backgroundColor: '{colors.accent-hover}'
  button-text:
    textColor: '#2453a2'
    padding: 5px 0
    height: 44px
  navigation:
    textColor: '#c6d3e5'
    rounded: '{rounded.navigation}'
    padding: 12px 14px
    height: 48px
  navigation-selected:
    backgroundColor: '{colors.accent-soft}'
    textColor: '#174dbd'
  inspector:
    backgroundColor: '{colors.sheet}'
    rounded: '{rounded.panel}'
    padding: '{spacing.panel}'
    width: 304px
  field:
    backgroundColor: '{colors.sheet}'
    textColor: '{colors.ink}'
    rounded: '{rounded.control}'
    padding: 10px 13px
    height: 46px
  photo-frame:
    backgroundColor: '{colors.stage}'
  object-label:
    backgroundColor: '{colors.annotation}'
    textColor: '#17273c'
    padding: 3px 6px
  source-tag:
    backgroundColor: '#fff3d8'
    textColor: '#76520d'
    rounded: '{rounded.tag}'
    padding: 4px 8px
  result-row:
    textColor: '{colors.ink}'
    rounded: '{rounded.index}'
    padding: 12px 10px
    height: 68px
  result-selected:
    backgroundColor: '{colors.accent-soft}'
---

# Design System: Lajur

## Overview

**Creative North Star: "Lembar inspeksi teknis"**

Kertas putih dingin, tinta biru, dan garis pemisah halus membentuk ruang kerja inspeksi yang tenang dan padat informasi. Navigasi biru tinta menjadi struktur yang menetap; foto, temuan, dan bukti pelat tetap menjadi materi utama yang diperiksa.

Kobalt menandai tindakan dan pilihan aktif. Amber menautkan nomor temuan dengan anotasi kendaraan. Manrope membawa bahasa antarmuka, sedangkan IBM Plex Mono menampilkan bacaan, ukuran, ID, skor, dan perintah yang benar-benar digunakan.

<!-- Provenance: code-led custom grounded candidate 5, seed 6a9e6499. Source: web/src/style.css, web/index.html, web/src/main.js. No raster comp or catalog world was adopted. -->

**Key Characteristics:**

- Kertas putih dingin dengan navigasi biru tinta.
- Kobalt untuk tindakan; amber untuk hubungan temuan dan anotasi.
- Foto aktual, bukti terkelompok, dan numerik monospace yang fungsional.
- Umpan balik keadaan yang singkat dan tetap terbaca dengan gerak dikurangi.

## Colors

Palet biru dingin menata pekerjaan; amber menjaga temuan terlihat di atas foto. Nilai normatif berada di frontmatter dan mengikuti properti CSS yang dikirim.

### Primary

- **Kobalt tindakan** (`accent`, `accent-hover`) mengisi tombol utama dan meter skor; varian lembut (`accent-soft`) mengisi pilihan navigasi dan baris temuan aktif.
- **Kobalt fokus** (`focus`) membingkai kontrol keyboard pada permukaan terang. Navigasi gelap memakai biru fokus lebih terang agar batas tetap terbaca.

### Secondary

- **Amber anotasi** (`annotation`) mengisi label kotak dan nomor baris terpilih. Tanda sumber sintetis menggunakan amber pucat dengan teks cokelat agar asal data tetap jelas.

### Tertiary

- **Hijau status** (`success`) menandai kesiapan atau hasil cocok; **merah tinjauan** (`danger`) menandai kesalahan dan hasil yang perlu diperiksa. Keduanya disertai teks keadaan.

### Neutral

- **Kertas dingin** (`paper`) menjadi latar ruang kerja; **putih panel** (`sheet`) mengisi area inspeksi dan kontrol.
- **Tinta blueprint** (`ink`) membawa teks utama; **tinta sekunder** (`muted`) membawa bantuan dan metadata; **garis dingin** (`rule`) memisahkan kelompok.
- **Biru tinta navigasi** (`sidebar`) menambatkan navigasi; **biru panggung** (`stage`) membingkai media aktual.

**The Action and Evidence Rule.** Gunakan kobalt untuk tindakan dan pilihan aktif, serta amber untuk anotasi kendaraan dan hubungan nomor temuan; pertahankan penanda sumber sintetis yang eksplisit.

## Typography

**Display / Body Font:** Manrope Variable, dengan Segoe UI dan sans-serif sebagai cadangan.
**Label / Mono Font:** IBM Plex Mono, dengan ui-monospace dan monospace sebagai cadangan.

Manrope memakai judul yang tegas dan rapat tanpa membesarkan tajuk menjadi hero pemasaran. IBM Plex Mono membawa informasi yang perlu dibaca sebagai nilai, bukan hiasan teknis.

### Hierarchy

- **Display** mengikuti token `display` untuk judul halaman; mengecil menjadi 1.7rem pada 740px ke bawah dan 1.5rem pada 460px ke bawah.
- **Headline** mengikuti token `headline` untuk judul kelompok bukti; mengecil menjadi 1.125rem pada 740px ke bawah.
- **Title** mengikuti token `title` untuk kepala panel. Subjudul memakai 1rem, bobot 750, tinggi baris 1.45, dan jarak huruf -0.015em.
- **Body** mengikuti token `body`; teks penjelas dan keadaan memakai 0.8125–0.9375rem dengan tinggi baris 1.6–1.8. Pengantar utama dibatasi 67ch.
- **Label** mengikuti token `label`; metadata kecil memakai 0.6875–0.75rem sesuai kepadatan komponennya.
- **Numeric** mengikuti token `numeric` untuk skor. Dimensi memakai 0.6875rem dan angka tabular; nomor temuan dan jumlah juga memakai monospace. Bacaan pelat dan blok perintah memiliki token tersendiri.

**The Real Readings Rule.** Pakai monospace pada bacaan pelat, skor, ukuran, ID, kode wilayah, dan perintah aktual; pertahankan teks antarmuka dalam Manrope.

## Layout

Navigasi desktop menetap di kiri (224px) dan konten bergeser dengan lebar yang sama. Area utama memiliki batas 1360px dengan ruang tepi total 72px. Header konteks memiliki tinggi minimum 68px. Workbench menempatkan media dan hasil pada kolom lentur, dengan inspector 304px di kanan; celah 20px. Inspector melekat 24px dari atas pada desktop. Temuan berada langsung di bawah media.

- Pada 1600px ke atas, inspector melebar menjadi 336px dengan celah 24px dan padding 25px.
- Pada 1220px ke bawah, navigasi menyempit menjadi 202px, inspector 280px, celah 16px, padding inspector 18px, dan ruang tepi total 48px.
- Pada 1000px ke bawah, navigasi menjadi baris horizontal di atas konten, offset kiri hilang, header menjadi minimum 54px, dan inspector berhenti melekat.
- Pada 740px ke bawah, urutan workbench menjadi kontrol, media, lalu hasil. Kontrol masih membagi pilihan dan unggah menjadi dua kolom. Bukti identitas serta persiapan eksperimen menjadi satu kolom; ruang tepi total 40px.
- Pada 600px ke bawah, baris ketersediaan model menjadi kelompok bertumpuk; kepala tabel tetap tersedia secara aksesibel. Tabel track tetap dapat digulir horizontal.
- Pada 460px ke bawah, kontrol menjadi satu kolom, navigasi memakai label pendek dengan nama aksesibel lengkap, input dan tombol NRKB bertumpuk, dan ruang tepi total 32px.

Jarak berulang memisahkan isi kontrol, panel, dan kelompok bukti tanpa membuat semua bagian menjadi kartu baru. Bingkai media mengikuti rasio aktual: lebar maksimum dihitung dari tinggi acuan 510px dan dibatasi 940px. Tinggi minimum panggung menurun dari 260px menjadi 230px pada tablet dan 200px pada ponsel sempit.

## Elevation & Depth

Permukaan utama rata, tanpa bayangan. Garis satu piksel dan perubahan warna permukaan membagi kedalaman; panggung media serta navigasi yang gelap membingkai kertas putih. Kotak kendaraan memakai garis amber tanpa bayangan hitam. Jangan membawa bayangan kotak dari sistem lama ke komponen baru.

**The Flat Inspection Rule.** Bangun hierarki melalui garis, ruang, dan warna permukaan; pertahankan panel inspeksi tanpa bayangan.

## Shapes

Panel utama memakai sudut lembut (`panel`), kontrol memakai `control`, navigasi desktop memakai `navigation`, dan wadah unggah serta tabel memakai `container`. Nomor temuan memakai `index`; tanda sumber memakai `tag`. Kotak anotasi tetap bersudut siku agar batas kendaraan dapat dibaca. Ikon memakai garis SVG dengan ujung membulat; tidak ada ikon glyph atau kisi blueprint dekoratif.

## Components

### Buttons

Tombol utama ringkas dan tegas: kobalt dengan teks putih, minimum 46px, padding 10px 17px, dan sudut kontrol. Hover memakai kobalt lebih gelap; tekan bergeser 1px. Warna dan gerak tekan berubah selama 160ms; easing gerak mengikuti cubic-bezier(.16, 1, .3, 1). Tombol nonaktif beropasitas 0.55. Aksi teks bergaris bawah memiliki minimum 44px. Contoh foto menjadi tombol putih berbingkai dengan thumbnail aktual dan latar biru lembut saat hover.

Fokus keyboard memakai outline 3px dengan offset 4px. Navigasi gelap mengganti warna outline ke biru terang. Tidak ada animasi masuk berurutan.

### Chips / Source Tags

Contoh NRKB adalah tombol monospace berbingkai, minimum 40px, dengan sudut 6px. Hover memakai biru lembut. Tanda sumber sintetis adalah label amber pucat yang selalu memiliki teks; jangan memperlakukannya sebagai tombol.

### Cards / Containers

Viewer, inspector, dan hasil memakai putih panel, garis dingin satu piksel, dan sudut panel. Inspector memiliki padding desktop 22px; hasil memiliki padding 21px 22px 8px. Kelompok identitas memakai satu wadah dengan pembagi antara observasi dan pencocokan; padding isi 25px, menyusut mengikuti breakpoint.

### Inputs / Fields

Input dan select memakai latar putih, garis #bdcadb, minimum 46px, padding 10px 13px, dan sudut kontrol. Hover menguatkan garis menjadi #7d93af dalam 150ms. Select memiliki panah SVG dengan ruang kanan 34px. NRKB menggunakan monospace, huruf kapital, dan jarak huruf 0.035em. Checkbox konfirmasi tetap native dengan aksen kobalt dan label yang dapat diklik. Kesalahan memakai teks keadaan merah; konfirmasi dan sumber sintetis tetap terlihat di dekat tindakan pencocokan.

### Navigation

Navigasi desktop memakai ikon SVG dan teks Manrope pada biru tinta. Tombol minimum 48px, padding 12px 14px, sudut 9px. Hover menggunakan permukaan biru lebih terang; pilihan aktif memakai biru pucat, teks kobalt gelap, dan bobot 750, dengan `aria-pressed`. Pada tablet tombol menjadi tab horizontal bersudut atas; pada ponsel sempit hanya label visual yang dipendekkan.

### Findings and Evidence

Baris temuan memakai nomor, label kendaraan, bacaan kandidat, skor monospace, dan meter kecil. Baris minimum 68px dengan padding 12px 10px; hover berubah dalam 170ms. Pilihan aktif memakai biru lembut, mengisi nomor dengan amber, dan menebalkan kotak kendaraan dari 2px menjadi 3px. Kotak lain meredup ke opasitas 0.42 dalam 180ms. Daftar memiliki tinggi maksimum 350px dan gulir vertikal.

Perubahan tampilan serta bukti foto memakai transisi visible-to-visible selama 180ms: opasitas 0.65 menuju 1 dengan cubic-bezier(.16, 1, .3, 1). Transisi tidak dimulai dari tidak terlihat dan tidak memindahkan tata letak. Pemilihan pada frame video tetap langsung.

### Loading and Reduced Motion

Pemrosesan menampilkan garis scan pada media aktual (2.2s linear, berulang), progress native, pesan status, dan tiga baris skeleton (1.5s ease-in-out, berulang bergantian). Baris skeleton kedua dan ketiga memiliki lebar 88% dan 72%. Area unggah mengubah garis dan latar dalam 180ms saat berkas diseret.

Saat `prefers-reduced-motion: reduce`, animasi tampilan/bukti dilewati; scan dan skeleton menjadi statis; pergeseran tombol dihilangkan; durasi transisi CSS menjadi 0.01ms dan gulir otomatis. Pesan, progress, dan keadaan tetap menyampaikan proses.

## Do's and Don'ts

### Do:

- **Do** pertahankan kaitan nomor antara temuan, anotasi kendaraan, dan bukti terpilih.
- **Do** gunakan kobalt untuk tindakan dan amber untuk anotasi serta nomor temuan terpilih.
- **Do** tampilkan bacaan, ukuran, skor, ID, dan perintah aktual dengan IBM Plex Mono.
- **Do** jaga fokus keyboard, nama aksesibel lengkap, dan umpan balik proses saat gerak dikurangi.
- **Do** pertahankan label sumber sintetis dan kelompok observasi yang berbeda dari pencocokan administrasi.

### Don't:

- **Don't** kembalikan palet krem/kuning tindakan, Instrument Sans, atau batas konten 1160px dari sistem terdahulu.
- **Don't** tambahkan kisi blueprint dekoratif atau angka teknis yang tidak merepresentasikan nilai aktual.
- **Don't** beri bayangan pada panel inspeksi atau mengganti foto kerja dengan ilustrasi dekoratif.
- **Don't** ubah transisi keadaan menjadi animasi masuk dari opasitas nol atau koreografi berurutan.

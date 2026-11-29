---
name: Lajur
description: Lembar survei jalan untuk membaca kendaraan dalam foto.
colors:
  paper: "#f6f4ed"
  sheet: "#fffefa"
  ink: "#222320"
  muted: "#585a50"
  rule: "#d9d6cb"
  accent: "#f8cc40"
  accent-hover: "#f0bc27"
  stage: "#292b26"
  focus: "#805c03"
typography:
  display:
    fontFamily: "Instrument Sans Variable, Segoe UI, sans-serif"
    fontSize: "3.8rem"
    fontWeight: 760
    lineHeight: 0.98
    letterSpacing: "-0.04em"
  title:
    fontFamily: "Instrument Sans Variable, Segoe UI, sans-serif"
    fontSize: "1.18rem"
    fontWeight: 725
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  body:
    fontFamily: "Instrument Sans Variable, Segoe UI, sans-serif"
    fontSize: "1.06rem"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "Instrument Sans Variable, Segoe UI, sans-serif"
    fontSize: "0.84rem"
    fontWeight: 650
rounded:
  index: "4px"
  action: "7px"
  control: "8px"
  panel: "12px"
spacing:
  narrow-panel: "17px"
  grid-column: "20px"
  panel: "22px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.ink}"
    rounded: "{rounded.action}"
    padding: "10px 20px"
  button-primary-hover:
    backgroundColor: "{colors.accent-hover}"
  mode-selected:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.sheet}"
    padding: "9px 6px"
  panel:
    backgroundColor: "{colors.sheet}"
    rounded: "{rounded.panel}"
    padding: "{spacing.panel}"
  photo-frame:
    backgroundColor: "{colors.stage}"
  object-label:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.ink}"
    padding: "2px 5px"
---

# Design System: Lajur

## Overview

**Creative North Star: "Lembar survei jalan"**

Permukaan krem, garis tipis, dan angka kecil mengambil bahasa visual dari lembar survei jalan. Foto menjadi tempat mencatat temuan. Panel analisis menata tindakan dan hasil di dekat foto.

Kuning rambu menghubungkan tombol unggah dengan kotak kendaraan. Setiap kotak memakai nomor yang sama dengan baris hasil sehingga foto dan daftar bisa dibaca bersamaan.

**Key Characteristics:**

- Foto dengan anotasi bernomor.
- Panel terang dengan garis pemisah tipis.
- Kuning rambu untuk tindakan utama dan temuan.

## Colors

### Primary

- **Kuning rambu** menandai tombol unggah, kotak, dan label kendaraan. Warna menguat saat tombol disorot.
- **Cokelat rambu** membingkai fokus keyboard pada permukaan terang.

### Neutral

- **Kertas krem** menjadi latar halaman dan kontrol pilihan mode.
- **Kertas panel** mengisi panel unggah, pratinjau, dan hasil.
- **Tinta arang** menjaga teks utama dan pilihan mode aktif terbaca. **Tinta abu zaitun** dipakai untuk bantuan, kredit, dan skor.
- **Garis kertas** membatasi panel dan membagi baris hasil.
- **Arang foto** mengisi ruang di sekeliling gambar.

## Typography

Instrument Sans Variable dipakai untuk judul, kontrol, dan hasil, dengan Segoe UI dan sans-serif sebagai cadangan. Judul halaman memakai bobot 760 dengan jarak huruf rapat. Judul panel memakai bobot 725. Dimensi foto dan skor menggunakan angka tabular agar mudah dibandingkan.

## Layout

Lebar konten dibatasi 1160px. Di desktop, foto menempati kolom lebar dan panel analisis berbagi kolom kanan dengan hasil. Pada lebar 800px ke bawah, urutannya analisis, foto, lalu hasil. Pada 412px ke bawah, judul dan label kotak mengecil agar tetap muat.

## Elevation & Depth

Panel diletakkan rata di atas latar dengan garis satu piksel. Bingkai foto yang gelap memisahkan gambar dari kertas. Garis gelap pada kedua sisi kotak menjaga batas terlihat di area foto yang terang dan gelap.

## Shapes

Panel memakai sudut 12px, kontrol 8px, tombol unggah 7px, dan nomor baris 4px. Kotak anotasi memakai sudut siku agar batas kendaraan jelas.

## Components

- **Tombol unggah** memakai warna kuning, ikon panah, dan tinggi minimum 46px. Aksi foto contoh dan coba lagi tampil sebagai tautan bergaris bawah.
- **Pilihan mode** memakai radio native dengan segmen aktif berwarna tinta. Teks bantuan mengikuti mode yang dipilih.
- **Area unggah** memakai garis putus-putus. Saat ada berkas yang diseret, warna latar dan garis berubah.
- **Baris hasil** menampilkan nomor, kelas, dan skor pada mode deteksi. Klik, Enter, atau Spasi menyorot kotak terkait. Pada mode klasifikasi, baris hanya menampilkan kelas dan skor.
- **Kotak kendaraan** memakai label bernomor. Kotak terpilih berada di depan, dengan kotak lain diredupkan.
- **Pratinjau foto** menampilkan judul, dimensi, dan kredit bila foto contoh sedang dipakai.

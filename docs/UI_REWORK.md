# Rework Next.js dan TypeScript

Lajur memprioritaskan riset foto/video dan pemeriksaan pelat rutin. Navigasi sekarang memakai rute `/`, `/video`, `/eksperimen`, dan `/panduan`. Toolbar sumber berada sebelum area foto dan hasil; penanda amber terhubung dengan baris kendaraan. Bukti citra dipisahkan secara visual dari pencocokan data sintetis.

Pembaruan setelah migrasi: OCR foto kini juga berjalan di browser, tanpa backend Python. Penyebab, perbaikan, dan batas uji terdapat pada [catatan OCR browser](BROWSER_OCR.md).

## Implementasi

- Next.js App Router dan React, dengan TypeScript `strict` untuk halaman, komponen, kontrak API, preprocessing, dan worker inferensi.
- Halaman serta metadata dirender di server. Interaksi, video, dan inferensi berada di komponen client. ONNX berjalan di worker terpisah; model diunduh saat diperlukan.
- FastAPI tetap menjadi backend riset. Route handler Next.js hanya meneruskan rute API yang digunakan aplikasi. `RESEARCH_API_URL` wajib diatur saat produksi memerlukan backend; tidak ada fallback localhost pada produksi.
- `predev` dan `prebuild` menyiapkan worker ESM, WASM ONNX, dan salinan protokol riset. Berkas hasil generasi tidak masuk Git.
- Entry, konfigurasi, dan kode JavaScript Vite lama dihapus setelah inferensi browser berhasil diuji melalui Next.js. FastAPI tidak lagi memasang direktori `web/dist`.

## Animate UI

Level **ringan/subtle**, sesuai pilihan pengguna. Tempo provider `0.85`; tidak ada animasi masuk yang menyembunyikan judul atau konten utama saat first paint.

Catalog yang dipakai: Button, CopyButton/CopyButtonIcon, Highlight, TabsHighlight, TabsContents/TabsContent, serta PageTransition resmi dari registry Animate UI melalui CLI shadcn. Tabs dan sorotan memakai token selection/slide; hasil pencocokan memakai token `transition.swap`. Perpindahan halaman menggunakan fade. Tombol mengikuti press feedback bawaan, tanpa hover scale tambahan.

`ReducedMotionConfig` dan `useShouldReduceMotion` menjaga preferensi gerak sistem. Pulse proses hanya berjalan saat terlihat dan tab aktif; perubahan status tetap terbaca. Fokus keyboard terlihat langsung. Mode Highlight parent digunakan untuk menghindari nested button pada primitive tab.

## Agent Ready Website Audit

Audit awal dilakukan pada deployment publik sebelum migrasi. Plugin menemukan canonical dan structured data yang belum tersedia; robots, sitemap, llms.txt serta versi Markdown juga belum tersedia. Tidak ada masalah kritis atau pemblokiran crawler.

Perbaikan: canonical per rute, metadata berbahasa Indonesia, JSON-LD `WebSite` dan `SoftwareApplication` dengan author individu yang nyata, `/robots.txt`, `/sitemap.xml`, `/llms.txt`, `/index.md`, serta tautan alternate Markdown. Form pencocokan menyediakan deklarasi WebMCP dengan nama/deskripsi tindakan dan checkbox konfirmasi wajib. Deklarasi ini bukan jaminan dukungan browser atau pemeringkatan.

Tidak dibuat Organization, identitas bisnis, MCP server, atau hasil akurasi baru yang tidak ada. Skor audit adalah pemeriksaan teknis deterministik; bukan jaminan peringkat pencarian atau penyebutan oleh AI.

Audit ulang halaman produksi setelah migrasi: SEO **20/20**, AXO **2/2**, dan satu temuan medium berupa Organization schema yang tidak diisi karena proyek memakai author individu. Canonical, schema, label kontrol, dan form deklaratif sudah lolos. Pemeriksaan robots dari plugin menyimpan hasil selama satu jam; hasil lama 404 tidak dipakai untuk menyimpulkan ketersediaan berkas pada versi baru.

## Verifikasi

Build produksi dan pemeriksaan TypeScript dilakukan, disertai uji browser untuk deteksi ONNX, klasifikasi, OCR melalui proxy, unggah foto/video, sorotan baris/box, konfirmasi pencocokan sintetis, navigasi keyboard tab, dan salin perintah eksperimen. Foto contoh menghasilkan dua deteksi motor dan tidak menghasilkan kandidat NRKB pada baseline OCR; UI menyampaikan hasil tersebut tanpa mengganti dengan data buatan. Fixture WebM VP8 selama tiga detik menghasilkan satu track dengan tiga frame sampel, pratinjau 640×480, dan kotak pada waktu sampel. Pembatalan video dan pesan codec yang tidak didukung juga diperiksa. Semua 13 tes pada `tests/test_research.py` lolos.

Layout diperiksa pada viewport desktop 1440×1000 dan ponsel 390×844. Preferensi reduced motion ditinjau pada provider, komponen resmi, dan loop proses; browser pengujian tidak menyediakan emulasi media untuk mengubah preferensi sistem.

Backend Python dan checkpoint khusus Bali tetap memiliki batas yang dijelaskan dalam `RESEARCH.md`. Migrasi frontend tidak melatih model baru atau mengubah sumber dataset.

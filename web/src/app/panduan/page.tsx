import type { Metadata } from "next";
import Link from "next/link";
import {
  Download,
  FileText,
  ImageIcon,
  ScanLine,
  Video,
  FlaskConical,
  Info,
} from "lucide-react";
import { PageHeading } from "@/components/page-heading";
export const metadata: Metadata = {
  title: "Panduan Riset Kendaraan",
  description:
    "Panduan analisis foto, OCR pelat, pelacakan video, pelatihan dan batas penggunaan Lajur.",
  alternates: {
    canonical: "/panduan",
    types: { "text/markdown": "/RESEARCH.md" },
  },
};
export default function GuidePage() {
  return (
    <>
      <PageHeading
        title="Panduan riset"
        description="Pahami alurnya, periksa sumbernya, dan gunakan setiap hasil sesuai batas model yang tersedia."
        extra={
          <a className="button secondary" href="/RESEARCH.md" download>
            <Download aria-hidden="true" />
            Protokol lengkap
          </a>
        }
      />
      <article className="guide-article">
        <section>
          <h2>
            <ImageIcon aria-hidden="true" />
            Mulai dari foto
          </h2>
          <p>
            Unggah foto JPG, PNG atau WebP maksimal 10 MB dan 32 megapiksel.
            Pilih metode, lalu tekan <strong>Analisis foto</strong>. Berkas
            tidak dikirim ke server sebelum analisis dijalankan.
          </p>
          <dl className="guide-definitions">
            <div>
              <dt>Deteksi kendaraan</dt>
              <dd>
                Menandai bus, mobil, motor, dan truk dalam satu foto. Piksel
                diproses di browser dengan model ONNX.
              </dd>
            </div>
            <div>
              <dt>OCR pelat</dt>
              <dd>
                Mode browser memakai Tesseract LSTM dan tidak mengirim foto ke
                server. Untuk foto kendaraan, pelat dicari pada kendaraan yang
                terdeteksi; jika belum terbaca, tekan Pilih area pelat dan
                tandai nomor utama. Kamu juga bisa mengatur batas area melalui
                keyboard. Mode server memakai EasyOCR jika backend riset
                terhubung. Hasil keduanya merupakan kandidat yang harus
                diperiksa pada foto.
              </dd>
            </div>
            <div>
              <dt>Klasifikasi foto</dt>
              <dd>
                Menghasilkan prediksi bus, mobil, atau motor untuk foto yang
                berfokus pada satu kendaraan.
              </dd>
            </div>
          </dl>
          <Link className="guide-link" href="/">
            Buka analisis foto
          </Link>
        </section>
        <section>
          <h2>
            <Video aria-hidden="true" />
            Telusuri video
          </h2>
          <p>
            Gunakan MP4, MOV atau WebM maksimal 100 MB dan dua menit. Untuk
            pratinjau browser, gunakan MP4 H.264 atau WebM VP8. Pilih sampling
            0,5–2 frame per detik, lalu jalankan analisis.
          </p>
          <p>
            Setiap track menggabungkan bacaan pelat dari beberapa frame. Tombol{" "}
            <strong>Lihat frame</strong> membuka bukti pada waktu sampel. Kotak
            tidak digambar seolah mengikuti kendaraan pada setiap frame. Oklusi
            dan interval sampling dapat mengubah ID.
          </p>
          <Link className="guide-link" href="/video">
            Buka pelacakan video
          </Link>
        </section>
        <section>
          <h2>
            <ScanLine aria-hidden="true" />
            Periksa bacaan sebelum mencocokkan
          </h2>
          <p>
            Pilih satu kendaraan, periksa potongan bukti bila tersedia, lalu
            koreksi NRKB lengkap. Centang konfirmasi sebelum pencocokan. Skor
            model adalah petunjuk keyakinan, bukan jaminan kebenaran.
          </p>
          <p>
            Pencocokan memakai tiga rekaman <strong>sintetis</strong>. Status
            PKB, pengesahan tahunan, dan masa berlaku STNK berasal dari data
            buatan. Lajur tidak terhubung ke Samsat atau layanan pemerintah dan
            tidak menampilkan identitas pemilik.
          </p>
        </section>
        <section>
          <h2>
            <FlaskConical aria-hidden="true" />
            Siapkan server dan eksperimen
          </h2>
          <p>
            Deteksi, klasifikasi, dan OCR foto browser dapat dipakai tanpa
            server Python. Pencocokan sintetis memakai database Neon melalui API
            Next.js, dengan koneksi yang diatur pada environment server. EasyOCR
            server dan video memerlukan backend riset. Untuk menjalankan secara
            lokal, instal dependensi lalu buka dua terminal:
          </p>
          <h3>Server riset · direktori proyek</h3>
          <pre>
            <code>
              python -m pip install -r requirements-research.txt{"\n"}python -m
              uvicorn api:app --host 127.0.0.1 --port 8000
            </code>
          </pre>
          <h3>Antarmuka · direktori web</h3>
          <pre>
            <code>npm ci{"\n"}npm run dev</code>
          </pre>
          <p>
            Antarmuka tersedia di <code>http://127.0.0.1:5173</code>. Pada
            deployment, alamat backend diatur melalui{" "}
            <code>RESEARCH_API_URL</code>. Unggahan besar memerlukan hosting
            backend dan batas request yang sesuai.
          </p>
          <Link className="guide-link" href="/eksperimen">
            Siapkan perintah eksperimen
          </Link>
        </section>
        <section>
          <h2>
            <Info aria-hidden="true" />
            Batas yang perlu diperhatikan
          </h2>
          <p>
            Detektor menggunakan baseline publik COCO. EasyOCR memakai model
            teks umum; tanpa checkpoint khusus, lokalisasi teks bukan detektor
            TNKB Bali yang tervalidasi. Model merek, model kendaraan, dan warna
            membutuhkan label serta checkpoint sendiri.
          </p>
          <p>
            Angka 99,25% pada arsip proyek merupakan hasil klasifikasi 400 foto
            arsip dengan split tertentu. Angka itu tidak mengukur akurasi OCR,
            video, atau performa lapangan di Bali. Dataset Bali beranotasi dan
            uji eksternal tetap diperlukan.
          </p>
          <a className="guide-link" href="/RESEARCH.md">
            <FileText aria-hidden="true" />
            Baca protokol dan batas implementasi lengkap
          </a>
        </section>
      </article>
    </>
  );
}

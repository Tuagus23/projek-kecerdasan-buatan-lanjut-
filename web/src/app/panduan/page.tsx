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
  title: "Panduan Penggunaan Lajur",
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
        title="Panduan penggunaan"
        description="Mulai dari foto, baca hasilnya, lalu periksa kembali nomor pelat. Pengaturan riset tersedia di bagian akhir."
        extra={
          <a className="button secondary" href="/RESEARCH.md" download>
            <Download aria-hidden="true" />
            Panduan riset lengkap
          </a>
        }
      />
      <article className="guide-article">
        <section>
          <h2>
            <ImageIcon aria-hidden="true" />
            Mulai dari foto
          </h2>
          <ol className="guide-start-steps">
            <li>
              <strong>Pilih foto.</strong> Gunakan JPG, PNG, atau WebP maksimal
              10 MB dan 32 megapiksel, atau coba foto contoh.
            </li>
            <li>
              <strong>Pilih pemeriksaan.</strong> Baca nomor pelat atau cari
              kendaraan dalam foto.
            </li>
            <li>
              <strong>Jalankan pemeriksaan.</strong> Tekan tombol biru, lalu
              lihat hasil di samping atau di bawah foto.
            </li>
          </ol>
          <p>
            Setelah kendaraan ditemukan, tekan{" "}
            <strong>Baca pelat dari foto ini</strong>. Foto tetap dipakai; pilih
            area pelat bila perlu, lalu jalankan pembacaan.
          </p>
          <dl className="guide-definitions">
            <div>
              <dt>Cari kendaraan</dt>
              <dd>
                Menandai bus, mobil, motor, dan truk dalam satu foto. Pilih
                salah satu hasil untuk melihat tandanya di foto. Batas skor
                minimum bisa diatur dari 10% sampai 90%, dengan bawaan 50%.
                Setelah analisis, mengganti batas langsung memperbarui kotak dan
                daftar hasil. Batas rendah dapat menampilkan prediksi salah atau
                kotak berulang.
              </dd>
            </div>
            <div>
              <dt>Baca nomor pelat</dt>
              <dd>
                Membaca huruf dan angka pada pelat. Jika belum terbaca, tekan{" "}
                <strong>Pilih area pelat</strong> dan tandai nomor utama. Foto
                diproses di perangkatmu pada pengaturan bawaan. Periksa kembali
                bacaan pada foto karena hasil otomatis dapat salah.
              </dd>
            </div>
            <div>
              <dt>Foto satu kendaraan</dt>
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
            Pilih video MP4, MOV, atau WebM maksimal dua menit dan 100 MB. Atur
            seberapa sering gambar diperiksa, lalu tekan Analisis video. MP4
            H.264 atau WebM VP8 dapat diputar pada pratinjau.
          </p>
          <p>
            Satu kendaraan diberi ID agar bisa ditelusuri pada beberapa gambar
            dari video. Tombol <strong>Lihat frame</strong> membuka gambar pada
            waktu pemeriksaan. Kendaraan yang tertutup objek lain bisa terbaca
            sebagai ID baru. Fitur video memerlukan server riset yang terhubung.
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
            Pilih hasil pemeriksaan, bandingkan nomor pelat dengan foto, lalu
            perbaiki huruf atau angka yang salah. Centang konfirmasi, kemudian
            tekan <strong>Cocokkan data contoh</strong>. Persentase keyakinan
            model bukan jaminan hasil yang benar.
          </p>
          <p>
            Pencocokan memakai tiga <strong>data contoh buatan</strong>. Status
            PKB, pengesahan tahunan, dan masa berlaku STNK berasal dari data
            buatan. Lajur tidak terhubung ke Samsat atau layanan pemerintah dan
            tidak menampilkan identitas pemilik.
          </p>
        </section>
        <details className="guide-technical">
          <summary>Untuk peneliti dan pengembang</summary>
          <section>
            <h2>
              <FlaskConical aria-hidden="true" />
              Siapkan server dan eksperimen
            </h2>
            <p>
              Deteksi, klasifikasi, dan OCR foto browser dapat dipakai tanpa
              server Python. Pencocokan sintetis memakai database Neon melalui
              API Next.js, dengan koneksi yang diatur pada environment server.
              EasyOCR server dan video memerlukan backend riset. Untuk
              menjalankan secara lokal, instal dependensi lalu buka dua
              terminal:
            </p>
            <h3>Server riset · direktori proyek</h3>
            <pre>
              <code>
                python -m pip install -r requirements-research.txt{"\n"}python
                -m uvicorn api:app --host 127.0.0.1 --port 8000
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
              TNKB Bali yang tervalidasi. Model merek, model kendaraan, dan
              warna membutuhkan label serta checkpoint sendiri.
            </p>
            <p>
              Angka 99,25% pada arsip proyek merupakan hasil klasifikasi 400
              foto arsip dengan split tertentu. Angka itu tidak mengukur akurasi
              OCR, video, atau performa lapangan di Bali. Dataset Bali
              beranotasi dan uji eksternal tetap diperlukan.
            </p>
            <a className="guide-link" href="/RESEARCH.md">
              <FileText aria-hidden="true" />
              Baca protokol dan batas implementasi lengkap
            </a>
          </section>
        </details>
      </article>
    </>
  );
}

import Link from "next/link";
export default function NotFound() {
  return (
    <section className="error-page">
      <h1>Halaman tidak ditemukan</h1>
      <p>Kembali ke ruang analisis untuk melanjutkan riset kendaraan.</p>
      <Link className="button primary" href="/">
        Buka analisis foto
      </Link>
    </section>
  );
}

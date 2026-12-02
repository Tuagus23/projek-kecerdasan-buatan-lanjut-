import type { Metadata } from "next";
import { PageHeading } from "@/components/page-heading";
import { AnalysisWorkspace } from "@/components/analysis-workspace";
export const metadata: Metadata = {
  title: "Analisis Foto Kendaraan",
  alternates: { canonical: "/", types: { "text/markdown": "/index.md" } },
};
export default function PhotoPage() {
  return (
    <>
      <PageHeading
        title="Analisis foto"
        description="Baca nomor pelat atau temukan kendaraan dalam foto. Pilih pemeriksaan, masukkan foto, lalu lihat hasilnya."
      />
      <AnalysisWorkspace kind="photo" />
    </>
  );
}

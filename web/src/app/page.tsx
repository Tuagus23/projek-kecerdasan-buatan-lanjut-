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
        title="Periksa foto kendaraan"
        description="Unggah foto, temukan kendaraan, lalu baca nomor pelatnya. Semua dimulai dari satu foto."
      />
      <AnalysisWorkspace kind="photo" />
    </>
  );
}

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
        description="Dari foto ke temuan yang bisa diperiksa. Deteksi kendaraan, tinjau pelat, dan telusuri setiap detail."
        extra={<span className="scope-badge">Bus · Mobil · Motor · Truk</span>}
      />
      <AnalysisWorkspace kind="photo" />
    </>
  );
}

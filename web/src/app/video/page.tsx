import type { Metadata } from "next";
import { PageHeading } from "@/components/page-heading";
import { AnalysisWorkspace } from "@/components/analysis-workspace";
export const metadata: Metadata = {
  title: "Pelacakan Video Kendaraan",
  description:
    "Telusuri ID kendaraan dan konsensus kandidat bacaan pelat dari frame sampel video. Analisis memerlukan server riset Python.",
  alternates: { canonical: "/video" },
};
export default function VideoPage() {
  return (
    <>
      <PageHeading
        title="Pelacakan video"
        description="Temukan kendaraan dan bacaan pelat dari beberapa gambar dalam video. Fitur ini memerlukan server riset yang terhubung."
        extra={<span className="scope-badge">Video hingga 2 menit</span>}
      />
      <AnalysisWorkspace kind="video" />
    </>
  );
}

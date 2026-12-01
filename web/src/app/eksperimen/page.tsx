import type { Metadata } from "next";
import { PageHeading } from "@/components/page-heading";
import { ResearchWorkspace } from "@/components/research-workspace";
export const metadata: Metadata = {
  title: "Model dan Eksperimen",
  description:
    "Periksa ketersediaan model deteksi, OCR, pelacakan dan atribut kendaraan, lalu siapkan perintah pelatihan.",
  alternates: { canonical: "/eksperimen" },
};
export default function ResearchPage() {
  return (
    <>
      <PageHeading
        title="Model & eksperimen"
        description="Ketahui model yang siap digunakan, siapkan pelatihan, dan evaluasi setiap tahap dengan protokol yang sama."
      />
      <ResearchWorkspace />
    </>
  );
}

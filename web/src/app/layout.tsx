import type { Metadata } from "next";
import localFont from "next/font/local";
import { Providers } from "@/components/providers";
import { AppSidebar, WorkspaceTopbar } from "@/components/app-shell";
import { PageTransition } from "@/components/animate-ui/components/page-transition";
import { SITE_URL, REPOSITORY_URL, siteDescription } from "@/lib/site";
import "./globals.css";
const manrope = localFont({
  src: "../../node_modules/@fontsource-variable/manrope/files/manrope-latin-wght-normal.woff2",
  variable: "--font-manrope",
  weight: "200 800",
  display: "swap",
});
const mono = localFont({
  src: "../../node_modules/@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-400-normal.woff2",
  variable: "--font-mono",
  weight: "400",
  display: "swap",
});
export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: {
    default: "Lajur — Ruang Riset Kendaraan dan TNKB Bali",
    template: "%s | Lajur",
  },
  description: siteDescription,
  applicationName: "Lajur",
  authors: [{ name: "Tuagus23", url: "https://github.com/Tuagus23" }],
  icons: { icon: "/media/lajur.svg" },
  openGraph: {
    type: "website",
    siteName: "Lajur",
    locale: "id_ID",
    title: "Lajur — Ruang riset kendaraan",
    description: siteDescription,
    images: [
      {
        url: "/media/jalan-jakarta.webp",
        width: 1200,
        height: 900,
        alt: "Contoh lalu lintas Jakarta untuk analisis kendaraan di Lajur",
      },
    ],
  },
  twitter: { card: "summary_large_image" },
  robots: { index: true, follow: true },
};
const structuredData = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebSite",
      "@id": `${SITE_URL}/#website`,
      name: "Lajur",
      url: SITE_URL,
      inLanguage: "id",
      description: siteDescription,
    },
    {
      "@type": "SoftwareApplication",
      "@id": `${SITE_URL}/#application`,
      name: "Lajur",
      url: SITE_URL,
      applicationCategory: "EducationalApplication",
      operatingSystem: "Web browser",
      description: siteDescription,
      author: {
        "@type": "Person",
        name: "Tuagus23",
        url: "https://github.com/Tuagus23",
      },
      sameAs: REPOSITORY_URL,
    },
  ],
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="id" className={`${manrope.variable} ${mono.variable}`}>
      <body>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: JSON.stringify(structuredData).replace(/</g, "\\u003c"),
          }}
        />
        <Providers>
          <a className="skip-link" href="#analisis">
            Lewati ke konten utama
          </a>
          <AppSidebar />
          <div className="app-main">
            <WorkspaceTopbar />
            <PageTransition effect="fade" className="route-content">
              <main id="analisis" className="workspace-main">
                {children}
              </main>
            </PageTransition>
            <footer className="workspace-footer">
              <span>Lajur · Riset kendaraan dan TNKB Bali</span>
              <span>
                Pencocokan sintetis. Tidak terhubung ke layanan pemerintah.
              </span>
              <a href="/index.md">Versi Markdown</a>
            </footer>
          </div>
        </Providers>
      </body>
    </html>
  );
}

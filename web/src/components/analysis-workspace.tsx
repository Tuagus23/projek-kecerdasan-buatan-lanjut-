"use client";

import {
  useRef,
  useState,
  useSyncExternalStore,
  type CSSProperties,
} from "react";
import {
  Crosshair,
  Download,
  FileImage,
  ImageIcon,
  Info,
  RefreshCw,
  ScanLine,
  ShieldCheck,
  Square,
  Upload,
  CheckCircle2,
  Fingerprint,
  ChevronDown,
} from "lucide-react";
import { Button } from "@animate-ui/react/primitives/buttons/button";
import {
  Highlight,
  HighlightItem,
} from "@animate-ui/react/primitives/effects/highlight";
import {
  Tabs,
  TabsContent,
  TabsContents,
  TabsHighlight,
  TabsHighlightItem,
  TabsList,
  TabsTrigger,
} from "@animate-ui/react/primitives/tabs";
import { useShouldReduceMotion } from "@animate-ui/react/utils/motion";
import { useInView } from "motion/react";
import { useAnalysis } from "@/hooks/use-analysis";
import { useResearch } from "./providers";
import { IdentityPanel } from "./identity-panel";
import { PlateRegion } from "./plate-region";
import {
  VEHICLE_LABELS,
  percentage,
  type Engine,
  type Vehicle,
} from "@/lib/types";
const methods: Array<{
  value: Engine;
  name: string;
  detail: string;
}> = [
  {
    value: "detection",
    name: "Cari kendaraan",
    detail:
      "Temukan bus, mobil, motor, dan truk dalam satu foto. Pilih hasil untuk melihat letaknya.",
  },
  {
    value: "research",
    name: "Baca nomor pelat",
    detail:
      "Baca huruf dan angka pada pelat. Gunakan foto yang jelas, lalu periksa kembali nomor yang terbaca.",
  },
  {
    value: "classification",
    name: "Foto satu kendaraan",
    detail:
      "Kenali jenis bus, mobil, atau motor dari foto yang berfokus pada satu kendaraan.",
  },
];
const subscribeVisibility = (listener: () => void) => {
  document.addEventListener("visibilitychange", listener);
  return () => document.removeEventListener("visibilitychange", listener);
};
function ProcessingIndicator() {
  const ref = useRef<HTMLSpanElement>(null),
    visible = useInView(ref);
  const pageVisible = useSyncExternalStore(
    subscribeVisibility,
    () => document.visibilityState === "visible",
    () => true,
  );
  const reduce = useShouldReduceMotion();
  return (
    <span
      ref={ref}
      className="processing-indicator"
      data-active={visible && pageVisible}
      data-reduced={reduce}
    >
      <ScanLine aria-hidden="true" />
    </span>
  );
}
export function AnalysisWorkspace() {
  const a = useAnalysis();
  const { state, refresh } = useResearch();
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const classification = a.engine === "classification";
  const result = a.photoResult;
  const width = a.photoResult?.width ?? a.source?.width ?? 1200;
  const height = a.photoResult?.height ?? a.source?.height ?? 900;
  const hasServerMethod = a.engine === "research" && a.ocrMode === "server";
  const browserOcr = a.engine === "research" && a.ocrMode === "browser";
  const ocrEnabled = a.engine === "research";
  const scoreFor = (object: Vehicle) =>
    ocrEnabled && object.plate ? object.plate.confidence : object.score;
  return (
    <>
      <section
        id="analysis-controls"
        className="analysis-toolbar"
        aria-label="Berkas dan metode analisis"
      >
        <h2 className="toolbar-heading">
          <span className="step-number">1</span> Unggah foto
        </h2>
        <div
          className="source-bar"
          data-dragging={dragging}
          onDragOver={(event) => {
            event.preventDefault();
            if (!a.busy) setDragging(true);
          }}
          onDragLeave={(event) => {
            if (!event.currentTarget.contains(event.relatedTarget as Node))
              setDragging(false);
          }}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            if (!a.busy) void a.acceptFile(event.dataTransfer.files[0]);
          }}
        >
          <input
            ref={input}
            id="media-file"
            type="file"
            accept={".jpg,.jpeg,.png,.webp"}
            hidden
            onChange={(event) => {
              void a.acceptFile(event.target.files?.[0]);
              event.target.value = "";
            }}
          />
          <Button
            className={`button ${a.source ? "secondary" : "primary"} upload-button`}
            onClick={() => input.current?.click()}
            disabled={a.busy || a.preparing}
          >
            <Upload aria-hidden="true" />
            {a.preparing ? "Menyiapkan…" : "Pilih foto"}
          </Button>
          <div className="source-description">
            <strong>{a.source?.name ?? "Pilih atau tarik foto ke sini"}</strong>
            <span>
              {dragging
                ? "Lepaskan berkas untuk mengunggah"
                : "JPG, PNG, WebP · maksimal 10 MB"}
            </span>
          </div>
          {
            <Button
              className="button quiet example-button"
              onClick={a.loadExample}
              disabled={a.busy}
            >
              <ImageIcon aria-hidden="true" />
              Coba foto contoh
            </Button>
          }
        </div>
        <h2 className="toolbar-heading method-heading">
          <span className="step-number">2</span> Pilih pemeriksaan
        </h2>
        {
          <Tabs
            value={a.engine}
            onValueChange={(value) => a.changeEngine(value as Engine)}
            className="method-tabs"
          >
            <TabsHighlight mode="parent" className="method-highlight">
              <TabsList className="method-list" aria-label="Metode analisis">
                {methods.map((method) => (
                  <TabsHighlightItem
                    key={method.value}
                    value={method.value}
                    asChild
                  >
                    <TabsTrigger
                      id={`method-${method.value}`}
                      className="method-trigger"
                      value={method.value}
                      disabled={a.busy}
                    >
                      <span>{method.name}</span>
                    </TabsTrigger>
                  </TabsHighlightItem>
                ))}
              </TabsList>
            </TabsHighlight>
            <TabsContents className="method-contents">
              {methods.map((method) => (
                <TabsContent
                  key={method.value}
                  value={method.value}
                  className="method-content"
                >
                  <p>
                    {method.value === "research" && a.ocrMode === "server"
                      ? "Foto dikirim ke server riset untuk dibaca. Periksa kembali nomor yang terbaca pada foto."
                      : method.detail}
                  </p>
                </TabsContent>
              ))}
            </TabsContents>
          </Tabs>
        }
        {a.engine === "detection" && (
          <div className="detection-options">
            <div>
              <label htmlFor="detection-threshold">Batas skor minimum</label>
              <p id="detection-threshold-help">
                Turunkan untuk melihat lebih banyak kandidat. Skor rendah lebih
                rentan salah atau berulang. Setelah analisis, hasil berubah
                langsung saat batas diganti.
              </p>
            </div>
            <select
              id="detection-threshold"
              value={a.detectionThreshold}
              disabled={a.busy || a.preparing}
              aria-describedby="detection-threshold-help"
              onChange={(event) =>
                a.changeDetectionThreshold(Number(event.target.value))
              }
            >
              {[10, 20, 30, 40, 50, 60, 70, 80, 90].map((score) => (
                <option key={score} value={score / 100}>
                  {score}%{score === 50 ? " (bawaan)" : ""}
                </option>
              ))}
            </select>
          </div>
        )}
        <div className="analysis-action">
          <p>
            {hasServerMethod
              ? "Berkas dikirim ke server saat dijalankan."
              : "Diproses di perangkatmu. Foto tidak diunggah ke server."}
          </p>
          <Button
            className="button primary run-button"
            onClick={() => void a.run()}
            disabled={a.busy || a.preparing || !a.source}
          >
            <ScanLine aria-hidden="true" />
            {a.busy
              ? "Menganalisis…"
              : a.engine === "research"
                ? "Baca nomor pelat"
                : a.engine === "detection"
                  ? "Cari kendaraan"
                  : "Kenali kendaraan"}
          </Button>
        </div>
        {a.engine === "research" && (
          <details className="processing-options">
            <summary>
              Pengaturan pembacaan{" "}
              <span>
                {a.ocrMode === "browser"
                  ? "Di perangkat ini"
                  : "Di server riset"}
              </span>
            </summary>
            <div className="ocr-options">
              <label htmlFor="ocr-engine">
                Tempat membaca pelat
                <select
                  id="ocr-engine"
                  value={a.ocrMode}
                  disabled={a.busy}
                  onChange={(event) =>
                    a.changeOcrMode(event.target.value as "browser" | "server")
                  }
                >
                  <option value="browser">Di perangkat ini (disarankan)</option>
                  <option value="server" disabled={state !== "online"}>
                    Server riset · EasyOCR
                    {state !== "online" ? " (belum terhubung)" : ""}
                  </option>
                </select>
              </label>
              <p>
                Foto buram, miring, atau pelat yang terlalu kecil dapat gagal
                dibaca. Pilihan server akan mengirim foto saat analisis dimulai.
              </p>
            </div>
          </details>
        )}
        {browserOcr && a.source && (
          <PlateRegion
            key={a.source.url}
            url={a.source.url}
            width={a.source.width}
            height={a.source.height}
            region={a.ocrRegion}
            disabled={a.busy || a.preparing}
            onChange={a.changeOcrRegion}
          />
        )}
      </section>
      {hasServerMethod && state === "offline" && (
        <div className="connection-notice" role="status">
          <Info aria-hidden="true" />
          <p>
            Metode ini memerlukan server riset.{" "}
            {"Deteksi dan klasifikasi foto tetap tersedia di browser."}
          </p>
          <Button className="text-button" onClick={() => void refresh()}>
            Periksa koneksi
          </Button>
        </div>
      )}
      <div className="inspection-grid">
        <figure className="media-viewer">
          <div className="viewer-header">
            <div>
              {<FileImage aria-hidden="true" />}
              <span>Pratinjau foto</span>
              {a.source?.example && <span className="tag neutral">Contoh</span>}
            </div>
            <span className="media-dimensions">
              {a.source ? `${width} × ${height}` : "Belum ada berkas"}
            </span>
          </div>
          <div
            className="media-stage"
            data-empty={!a.source}
            aria-busy={a.busy}
          >
            {a.source ? (
              <div
                className="media-frame"
                style={
                  {
                    "--media-max-width": `${(480 * width) / height}px`,
                  } as CSSProperties
                }
              >
                {
                  <img
                    src={a.source.url}
                    width={a.source.width}
                    height={a.source.height}
                    alt={
                      a.source.example
                        ? a.source.exampleKind === "plate"
                          ? "Contoh gambar pelat sintetis untuk mencoba OCR"
                          : "Lalu lintas di Jalan Casablanca, Jakarta, untuk contoh deteksi kendaraan"
                        : "Foto kendaraan yang dipilih untuk analisis"
                    }
                  />
                }
                {!classification && (
                  <div className="vehicle-overlays" aria-hidden="true">
                    {a.objects.map(
                      (object, index) =>
                        object.box && (
                          <div
                            key={`${index}-${object.label}`}
                            className={`vehicle-box ${index === a.selected ? "selected" : ""}`}
                            style={{
                              left: `${(object.box[0] / width) * 100}%`,
                              top: `${(object.box[1] / height) * 100}%`,
                              width: `${((object.box[2] - object.box[0]) / width) * 100}%`,
                              height: `${((object.box[3] - object.box[1]) / height) * 100}%`,
                            }}
                          >
                            <span
                              className={
                                object.box[0] / width > 0.75 ? "align-end" : ""
                              }
                            >
                              {index + 1}{" "}
                              {object.label === "unknown" && object.plate
                                ? "Pelat"
                                : VEHICLE_LABELS[object.label]}
                            </span>
                          </div>
                        ),
                    )}
                  </div>
                )}
              </div>
            ) : (
              <div className="media-empty">
                {<ImageIcon aria-hidden="true" />}
                <strong>{"Foto kendaraanmu tampil di sini"}</strong>
                <p>
                  {
                    "Pilih foto di atas atau coba foto contoh. Hasil analisis akan ditampilkan di sebelahnya."
                  }
                </p>
                {<span>JPG, PNG, WebP · maksimal 10 MB</span>}
              </div>
            )}
            {a.busy && (
              <div className="stage-processing">
                <ProcessingIndicator />
                <span>
                  {a.phase === "loading" ? "Analisis berlangsung" : ""}
                </span>
              </div>
            )}
          </div>
          <figcaption className="viewer-caption">
            <p>
              {a.source
                ? "Pilih baris hasil untuk menyorot kendaraan dan melihat buktinya."
                : "Gunakan foto yang terang agar kendaraan dan nomor pelat terlihat jelas."}
            </p>
            {a.source?.exampleKind === "plate" && (
              <span>
                Foto dan nomor pelat buatan untuk mencoba aplikasi. Contoh ini
                tidak mengukur ketepatan pada foto kendaraan asli.
              </span>
            )}
            {a.source?.exampleKind === "traffic" && (
              <span>
                <a
                  href="https://commons.wikimedia.org/wiki/File:Traffic_in_the_street_of_Casablanca,_Jakarta;_November_2011.jpg"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Foto Nugroho Adie
                </a>{" "}
                ·{" "}
                <a
                  href="https://creativecommons.org/licenses/by/2.0/"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  CC BY 2.0
                </a>{" "}
                · Bukan dataset uji Bali
              </span>
            )}
          </figcaption>
        </figure>
        <section className="findings-panel" aria-labelledby="findings-title">
          <div className="panel-title">
            <div className="findings-title">
              <h2 id="findings-title">
                {classification
                  ? "Perkiraan jenis kendaraan"
                  : browserOcr
                    ? "Nomor pelat yang terbaca"
                    : "Hasil pemeriksaan"}
              </h2>
              {result && (
                <span className="result-count">
                  {a.objects.length}
                  {classification ? " kelas" : ""}
                </span>
              )}
            </div>
            <Crosshair aria-hidden="true" />
          </div>

          <div
            className="analysis-status"
            role="status"
            aria-live="polite"
            data-state={a.phase}
          >
            {a.message}
          </div>
          {a.busy && (
            <>
              <progress
                className="analysis-progress"
                aria-label="Kemajuan analisis"
              />
              <div className="result-skeleton" aria-hidden="true">
                <span />
                <span />
                <span />
              </div>
              <Button
                className="button quiet cancel-button"
                onClick={() => a.cancel()}
              >
                <Square aria-hidden="true" />
                Batalkan analisis
              </Button>
            </>
          )}
          {!a.busy && !a.objects.length && (
            <div className="findings-empty">
              <Crosshair aria-hidden="true" />
              <strong>
                {a.phase === "error"
                  ? "Analisis belum berhasil"
                  : result
                    ? browserOcr
                      ? "Pelat belum terbaca"
                      : "Belum ada kendaraan terdeteksi"
                    : "Hasil akan muncul di sini"}
              </strong>
              <p>
                {a.phase === "error"
                  ? "Periksa pesan di atas, lalu jalankan kembali atau pilih berkas lain."
                  : result
                    ? browserOcr
                      ? "Pilih area yang mengelilingi nomor pelat, lalu jalankan analisis kembali. Gunakan foto tajam dengan huruf yang cukup besar."
                      : "Coba turunkan batas skor atau gunakan foto yang lebih dekat dan terang."
                    : browserOcr
                      ? "Pilih foto, lalu tekan Baca nomor pelat. Kamu juga bisa mencoba foto contoh."
                      : "Pilih foto, lalu jalankan pemeriksaan. Pilih kendaraan pada hasil untuk melihat tandanya di foto."}
              </p>
              {a.phase === "error" && (
                <Button
                  className="button secondary"
                  onClick={() => void a.run()}
                >
                  <RefreshCw aria-hidden="true" />
                  Coba lagi
                </Button>
              )}
            </div>
          )}
          {a.objects.length > 0 && (
            <Highlight
              mode="parent"
              as="ol"
              controlledItems
              value={classification ? null : String(a.selected)}
              hover
              click
              className="finding-highlight"
              containerClassName="findings-list"
              aria-label="Hasil analisis per kendaraan"
            >
              {a.objects.map((object, index) => (
                <HighlightItem
                  key={`${index}-${object.label}`}
                  value={String(index)}
                  asChild
                >
                  <li>
                    {classification ? (
                      <div className="finding-row classification-row">
                        <span className="finding-name">
                          {object.label === "unknown" && object.plate
                            ? "Nomor pelat"
                            : VEHICLE_LABELS[object.label]}
                          {index === 0 && <small>Prediksi utama</small>}
                        </span>
                        <span className="finding-score">
                          {percentage(object.score)}
                        </span>
                      </div>
                    ) : (
                      <Button
                        className="finding-row"
                        aria-pressed={index === a.selected}
                        onClick={() => a.setSelected(index)}
                      >
                        <span className="finding-number">
                          {String(index + 1).padStart(2, "0")}
                        </span>
                        <span className="finding-name">
                          {object.label === "unknown" && object.plate
                            ? "Nomor pelat"
                            : VEHICLE_LABELS[object.label]}
                          <small>
                            {object.plate?.nrkb ??
                              (ocrEnabled
                                ? "Nomor pelat belum terbaca"
                                : "Pilih untuk memeriksa")}
                          </small>
                        </span>
                        <span className="finding-score">
                          {scoreFor(object) == null
                            ? "—"
                            : percentage(scoreFor(object))}
                          <span className="score-track" aria-hidden="true">
                            <span
                              style={{
                                width: `${Math.max(0, Math.min(1, scoreFor(object) ?? 0)) * 100}%`,
                              }}
                            />
                          </span>
                        </span>
                      </Button>
                    )}
                  </li>
                </HighlightItem>
              ))}
            </Highlight>
          )}
          {result && a.engine !== "research" && (
            <div className="next-action">
              <span>Langkah berikutnya</span>
              <Button
                className="button secondary"
                onClick={() => {
                  a.changeEngine("research");
                  document.getElementById("method-research")?.focus();
                  document.getElementById("analysis-controls")?.scrollIntoView({
                    block: "start",
                    behavior: "instant",
                  });
                }}
              >
                <ScanLine aria-hidden="true" /> Baca pelat dari foto ini
              </Button>
              <p>
                Foto tetap dipakai. Pilih area pelat bila perlu, lalu jalankan
                pembacaan.
              </p>
            </div>
          )}
          {a.selectedVehicle && !classification && ocrEnabled && (
            <a className="inspect-link" href="#identitas">
              <Fingerprint aria-hidden="true" />
              Periksa nomor dan detail
              <ChevronDown aria-hidden="true" />
            </a>
          )}
          {a.objects.length > 0 && (
            <p className="field-help result-score-help">
              Persentase menunjukkan keyakinan model, bukan jaminan hasil yang
              benar.
            </p>
          )}
          {result && (
            <Button
              className="button quiet export-button"
              onClick={a.exportResults}
            >
              <Download aria-hidden="true" />
              Unduh hasil JSON
            </Button>
          )}
          <details className="model-details">
            <summary>Detail model</summary>
            <p className="model-caption">
              {hasServerMethod
                ? "SSDLite + EasyOCR"
                : classification
                  ? "MobileNetV3 Small"
                  : browserOcr
                    ? "Tesseract LSTM · OCR browser"
                    : "SSDLite · COCO"}
            </p>
          </details>
          <div className="inspector-note">
            {hasServerMethod ? (
              <Info aria-hidden="true" />
            ) : (
              <ShieldCheck aria-hidden="true" />
            )}
            <p>
              {hasServerMethod
                ? "Berkas dikirim ke server riset saat analisis dijalankan. Bacaan OCR tetap perlu diperiksa."
                : "Foto diproses di perangkatmu. Penggunaan pertama perlu mengunduh model."}
            </p>
          </div>
        </section>
      </div>
      <IdentityPanel
        vehicle={classification ? undefined : a.selectedVehicle}
        engine={a.engine}
      />
      <div className="workflow-reminder">
        <CheckCircle2 aria-hidden="true" />
        <p>
          <strong>Periksa kembali hasilnya pada foto.</strong> Model dapat salah
          membaca. Pencocokan memakai data contoh buatan untuk penelitian.
        </p>
      </div>
    </>
  );
}

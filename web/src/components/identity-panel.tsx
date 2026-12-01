"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  BadgeCheck,
  ClipboardCheck,
  Fingerprint,
  Info,
  ScanLine,
} from "lucide-react";
import { Button } from "@animate-ui/react/primitives/buttons/button";
import { AnimatePresence, motion } from "motion/react";
import { useMotionTokens } from "@animate-ui/react/utils/motion";
import { api } from "@/lib/api";
import { useResearch } from "./providers";
import {
  COLOR_LABELS,
  VEHICLE_LABELS,
  percentage,
  type Engine,
  type Vehicle,
  type Verification,
} from "@/lib/types";
type Props = { vehicle?: Vehicle; engine: Engine; kind: "photo" | "video" };
const syntheticPlates = ["DK1234ABC", "DK5678XYZ", "DK9012BUS"];
function displayPlate(value: string) {
  return value.replace(/^([A-Z]+)(\d+)([A-Z]+)$/, "$1 $2 $3");
}
function date(value: string) {
  return new Intl.DateTimeFormat("id-ID", {
    dateStyle: "medium",
    timeZone: "Asia/Singapore",
  }).format(new Date(`${value}T00:00:00Z`));
}
export function IdentityPanel({ vehicle, engine, kind }: Props) {
  const [nrkb, setNrkb] = useState(""),
    [confirmed, setConfirmed] = useState(false);
  const [output, setOutput] = useState<Verification | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const request = useRef<AbortController | null>(null);
  const { transition } = useMotionTokens();
  const { databaseState, refresh } = useResearch();
  const ocrEnabled = kind === "video" || engine === "research";
  useEffect(() => {
    request.current?.abort();
    setNrkb(vehicle?.plate?.nrkb ?? "");
    setConfirmed(false);
    setOutput(null);
    setError("");
    setBusy(false);
    return () => request.current?.abort();
  }, [vehicle]);
  function editPlate(value: string) {
    request.current?.abort();
    setNrkb(value.toUpperCase());
    setConfirmed(false);
    setOutput(null);
    setError("");
    setBusy(false);
  }
  async function verify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!confirmed) return;
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setError("");
    setOutput(null);
    try {
      const observed = vehicle
        ? {
            vehicle_type: vehicle.label,
            ...Object.fromEntries(
              Object.entries(vehicle.attributes ?? {}).map(([key, value]) => [
                key,
                value?.label,
              ]),
            ),
          }
        : null;
      const result = await api<Verification>("/verify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nrkb, confirmed, observed }),
        signal: controller.signal,
      });
      if (!controller.signal.aborted) setOutput(result);
    } catch (error) {
      if (!controller.signal.aborted)
        setError(
          error instanceof Error
            ? error.message
            : "Pencocokan belum dapat diproses.",
        );
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  return (
    <section
      id="identitas"
      className="identity-section"
      aria-labelledby="identity-heading"
    >
      <div className="section-heading">
        <div>
          <h2 id="identity-heading">Dari temuan ke identitas</h2>
          <p>
            Periksa bukti citra terlebih dahulu, lalu cocokkan kandidat NRKB.
          </p>
        </div>
        <span className="section-context">
          <Fingerprint aria-hidden="true" />
          Pemeriksaan manusia
        </span>
      </div>
      <div className="identity-grid">
        <section className="evidence-panel" aria-labelledby="evidence-title">
          <div className="panel-title">
            <h3 id="evidence-title">Bukti teramati</h3>
            <ScanLine aria-hidden="true" />
          </div>
          {!vehicle ? (
            <div className="evidence-empty">
              <Fingerprint aria-hidden="true" />
              <strong>Pilih kendaraan untuk melihat buktinya</strong>
              <p>
                Jenis kendaraan, bacaan pelat, dan atribut yang tersedia akan
                muncul di sini.
              </p>
            </div>
          ) : (
            <div className="evidence-details">
              {vehicle.plate?.evidence && (
                <img
                  className="plate-crop"
                  src={vehicle.plate.evidence}
                  width={360}
                  height={140}
                  alt="Potongan foto yang digunakan untuk membaca pelat kendaraan terpilih"
                />
              )}
              <span className="field-caption">
                {ocrEnabled ? "Kandidat bacaan pelat" : "Pelat nomor"}
              </span>
              <p className="plate-reading">
                {vehicle.plate?.nrkb
                  ? displayPlate(vehicle.plate.nrkb)
                  : ocrEnabled
                    ? "Belum terbaca"
                    : "Tidak dianalisis"}
              </p>
              {!ocrEnabled && (
                <p className="muted small">
                  Pilih metode OCR pelat untuk membaca nomor registrasi dari
                  foto.
                </p>
              )}
              <dl className="detail-list">
                <div>
                  <dt>Jenis kendaraan</dt>
                  <dd>{VEHICLE_LABELS[vehicle.label]}</dd>
                </div>
                <div>
                  <dt>Skor deteksi</dt>
                  <dd>{percentage(vehicle.score)}</dd>
                </div>
                {ocrEnabled && (
                  <>
                    <div>
                      <dt>Skor OCR</dt>
                      <dd>{percentage(vehicle.plate?.confidence)}</dd>
                    </div>
                    <div>
                      <dt>Lokalisasi pelat</dt>
                      <dd>
                        {vehicle.plate?.method ?? "Pelat belum ditemukan"}
                      </dd>
                    </div>
                  </>
                )}
                {(["make", "model", "color"] as const).map((key, index) => (
                  <div key={key}>
                    <dt>{["Merek", "Model", "Warna"][index]}</dt>
                    <dd>
                      {vehicle.attributes?.[key]
                        ? `${COLOR_LABELS[vehicle.attributes[key].label] ?? vehicle.attributes[key].label} · ${percentage(vehicle.attributes[key].confidence)}`
                        : "Model belum dilatih"}
                    </dd>
                  </div>
                ))}
                {vehicle.consensus && (
                  <div>
                    <dt>Konsensus track</dt>
                    <dd>
                      {vehicle.consensus.nrkb} · {vehicle.consensus.count}{" "}
                      bacaan
                    </dd>
                  </div>
                )}
              </dl>
            </div>
          )}
          <p className="evidence-note">
            <Info aria-hidden="true" />
            OCR merupakan kandidat bacaan. Periksa atau koreksi berdasarkan foto
            sebelum pencocokan.
          </p>
        </section>
        <section
          className="verification-panel"
          aria-labelledby="verification-title"
        >
          <div className="panel-title">
            <h3 id="verification-title">Pencocokan administrasi</h3>
            <span className="tag synthetic">Data sintetis</span>
          </div>
          <p className="muted small">
            Uji pencocokan menggunakan rekaman buatan. Bukan verifikasi
            pemerintah.
          </p>
          <div className="database-connection" role="status">
            <span className="status-dot" data-state={databaseState} />
            <span>
              {databaseState === "online"
                ? "Neon terhubung · data sintetis"
                : databaseState === "checking"
                  ? "Memeriksa database Neon…"
                  : "Database Neon belum terhubung"}
            </span>
            {databaseState === "offline" && (
              <Button className="text-button" onClick={() => void refresh()}>
                Periksa ulang
              </Button>
            )}
          </div>
          <form
            id="verification-form"
            toolname="match_synthetic_vehicle_plate"
            tooldescription="Cocokkan NRKB dengan tiga rekaman penelitian sintetis, setelah pengguna memeriksa bacaan dan memberikan konfirmasi. Bukan pemeriksaan data pemerintah."
            onSubmit={verify}
          >
            <label htmlFor="nrkb">Nomor registrasi kendaraan (NRKB)</label>
            <div className="plate-input-row">
              <input
                id="nrkb"
                name="nrkb"
                placeholder="DK 1234 ABC"
                value={nrkb}
                onChange={(event) => editPlate(event.target.value)}
                maxLength={24}
                autoComplete="off"
                spellCheck={false}
                required
                aria-describedby="plate-hint"
              />
              <Button className="button primary" disabled={busy} type="submit">
                <ClipboardCheck aria-hidden="true" />
                {busy ? "Mencocokkan…" : "Cocokkan"}
              </Button>
            </div>
            <p id="plate-hint" className="field-help">
              Isi kode wilayah, nomor, dan seri huruf. Atau coba salah satu
              contoh berikut.
            </p>
            <div className="sample-plates" aria-label="Contoh pelat sintetis">
              {syntheticPlates.map((plate) => (
                <Button
                  className="plate-sample"
                  type="button"
                  key={plate}
                  onClick={() => editPlate(plate)}
                >
                  {displayPlate(plate)}
                </Button>
              ))}
            </div>
            <label className="confirmation">
              <input
                type="checkbox"
                id="confirm-nrkb"
                name="confirmed"
                checked={confirmed}
                onChange={(event) => setConfirmed(event.target.checked)}
                required
              />
              <span>
                Saya sudah memeriksa atau mengoreksi NRKB yang akan dicocokkan.
              </span>
            </label>
          </form>
          <div
            className="verification-status"
            role="status"
            aria-live="polite"
            data-state={error ? "error" : output?.decision}
          >
            {busy
              ? "Mencocokkan NRKB dengan data sintetis…"
              : error ||
                output?.reason ||
                "Belum ada pencocokan. Sumber ini bukan data pemerintah."}
          </div>
          <AnimatePresence initial={false}>
            {output?.record && (
              <motion.div
                key="verification-result"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1, transition: transition.swap }}
                exit={{ opacity: 0, transition: transition.swap }}
              >
                <div className="matched-record-heading">
                  <BadgeCheck aria-hidden="true" />
                  Rekaman sintetis ditemukan
                </div>
                <dl className="detail-list">
                  <div>
                    <dt>Kendaraan</dt>
                    <dd>
                      {output.record.make} {output.record.model} ·{" "}
                      {VEHICLE_LABELS[output.record.vehicle_type]}
                    </dd>
                  </div>
                  <div>
                    <dt>Warna</dt>
                    <dd>
                      {COLOR_LABELS[output.record.color] ?? output.record.color}
                    </dd>
                  </div>
                  <div>
                    <dt>PKB tahunan</dt>
                    <dd>
                      {output.record.annual_tax_status === "ACTIVE"
                        ? "Aktif"
                        : "Lewat jatuh tempo"}{" "}
                      · {date(output.record.annual_tax_due)}
                    </dd>
                  </div>
                  <div>
                    <dt>Pengesahan tahunan</dt>
                    <dd>
                      {output.record.annual_validation_status === "ACTIVE"
                        ? "Aktif sampai"
                        : "Berakhir pada"}{" "}
                      {date(output.record.annual_validation_until)}
                    </dd>
                  </div>
                  <div>
                    <dt>Masa berlaku STNK</dt>
                    <dd>
                      {output.record.stnk_status === "VALID"
                        ? "Berlaku sampai"
                        : "Berakhir pada"}{" "}
                      {date(output.record.stnk_valid_until)}
                    </dd>
                  </div>
                  {output.mismatches.length > 0 && (
                    <div>
                      <dt>Perlu tinjauan</dt>
                      <dd>{output.mismatches.join(", ")}</dd>
                    </div>
                  )}
                  <div>
                    <dt>Sumber</dt>
                    <dd>Neon · database penelitian sintetis.</dd>
                  </div>
                </dl>
              </motion.div>
            )}
          </AnimatePresence>
        </section>
      </div>
    </section>
  );
}

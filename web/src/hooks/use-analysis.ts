"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, downloadFile } from "@/lib/api";
import { analyze, cancelBrowserAnalysis } from "@/lib/inference";
import {
  DEFAULT_DETECTION_THRESHOLD,
  MIN_DETECTION_THRESHOLD,
  validateDetectionThreshold,
} from "@/lib/detection";
import { readPlatesInBrowser } from "@/lib/plate-ocr";
import type {
  Box,
  Engine,
  Job,
  JobProgress,
  PhotoResult,
  Track,
  Vehicle,
  VideoResult,
} from "@/lib/types";
import { VEHICLE_LABELS } from "@/lib/types";
export type MediaSource = {
  name: string;
  url: string;
  file: File | null;
  example: boolean;
  exampleKind?: "traffic" | "plate";
  width: number;
  height: number;
  duration?: number;
};
export const EXAMPLE: MediaSource = {
  name: "Lalu lintas Jakarta",
  url: "/media/jalan-jakarta.webp",
  file: null,
  example: true,
  exampleKind: "traffic",
  width: 1200,
  height: 900,
};
const PLATE_EXAMPLE: MediaSource = {
  name: "Contoh pelat buatan",
  url: "/media/contoh-pelat.png",
  file: null,
  example: true,
  exampleKind: "plate",
  width: 640,
  height: 200,
};
type Phase = "idle" | "loading" | "done" | "error";
function pause(ms: number, signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const onAbort = () => {
      clearTimeout(timer);
      reject(new DOMException("Dibatalkan", "AbortError"));
    };
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    if (signal.aborted) onAbort();
    else signal.addEventListener("abort", onAbort, { once: true });
  });
}
export function useAnalysis(kind: "photo" | "video") {
  const [source, setSource] = useState<MediaSource | null>(null);
  const [detectionThreshold, setDetectionThreshold] = useState(
    DEFAULT_DETECTION_THRESHOLD,
  );
  const [engine, setEngine] = useState<Engine>("detection");
  const [ocrMode, setOcrMode] = useState<"browser" | "server">("browser");
  const [ocrRegion, setOcrRegion] = useState<Box | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [message, setMessage] = useState(
    kind === "photo"
      ? "Pilih foto atau analisis contoh untuk memulai."
      : "Unggah video untuk memulai pelacakan.",
  );
  const [photoResult, setPhotoResult] = useState<PhotoResult | null>(null);
  const [videoResult, setVideoResult] = useState<VideoResult | null>(null);
  const [progress, setProgress] = useState<JobProgress | null>(null);
  const [selected, setSelected] = useState(0);
  const [sampleFps, setSampleFps] = useState("1");
  const [time, setTime] = useState(0);
  const [codecError, setCodecError] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const sequence = useRef(0),
    controller = useRef<AbortController | null>(null),
    jobId = useRef<string | null>(null),
    objectUrl = useRef<string | null>(null);
  const cancel = useCallback((announce = true) => {
    sequence.current++;
    controller.current?.abort();
    cancelBrowserAnalysis();
    setPreparing(false);
    const id = jobId.current;
    jobId.current = null;
    if (id) void api(`/jobs/${id}`, { method: "DELETE" }).catch(() => {});
    if (announce) {
      setPhase("idle");
      setProgress(null);
      setMessage("Analisis dibatalkan. Kamu dapat menjalankannya kembali.");
    }
  }, []);
  useEffect(
    () => () => {
      cancel(false);
      if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
    },
    [cancel],
  );
  const clear = useCallback(() => {
    setPhotoResult(null);
    setVideoResult(null);
    setProgress(null);
    setSelected(0);
    setTime(0);
    setPhase("idle");
  }, []);
  function changeEngine(next: Engine) {
    cancel(false);
    clear();
    setEngine(next);
    setMessage(
      "Pilihan diperbarui. Tekan tombol pemeriksaan untuk melihat hasilnya.",
    );
  }
  function changeDetectionThreshold(threshold: number) {
    validateDetectionThreshold(threshold);
    setDetectionThreshold(threshold);
    setSelected(0);
  }
  function changeOcrMode(mode: "browser" | "server") {
    cancel(false);
    clear();
    setOcrMode(mode);
    setMessage(
      mode === "browser"
        ? "Pelat siap dibaca di perangkatmu. Pilih area pelat bila perlu, lalu jalankan pemeriksaan."
        : "Foto akan dikirim ke server riset saat analisis dijalankan.",
    );
  }
  function changeOcrRegion(region: Box | null) {
    cancel(false);
    clear();
    setOcrRegion(region);
    setMessage(
      region
        ? "Area pelat dipilih. Jalankan analisis untuk membacanya."
        : "Seluruh foto akan diperiksa. Jalankan analisis untuk membaca pelat.",
    );
  }
  async function acceptFile(file?: File) {
    if (!file) return;
    const isVideo = kind === "video";
    if (
      !(isVideo ? /\.(mp4|mov|webm)$/i : /\.(jpe?g|png|webp)$/i).test(
        file.name,
      ) ||
      file.size > (isVideo ? 100 : 10) * 1024 * 1024
    ) {
      setPhase("error");
      setMessage(
        isVideo
          ? "Gunakan MP4, MOV atau WebM maksimal 100 MB."
          : "Gunakan JPG, PNG atau WebP maksimal 10 MB.",
      );
      return;
    }
    cancel(false);
    clear();
    setPreparing(true);
    const id = sequence.current,
      url = URL.createObjectURL(file);
    try {
      let width = 640,
        height = 480;
      if (!isVideo) {
        const image = new Image();
        image.src = url;
        await image.decode();
        width = image.naturalWidth;
        height = image.naturalHeight;
        if (width * height > 32_000_000)
          throw new Error("Gunakan foto maksimal 32 megapiksel.");
      }
      if (id !== sequence.current) {
        URL.revokeObjectURL(url);
        return;
      }
      if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
      objectUrl.current = url;
      setSource({ name: file.name, url, file, example: false, width, height });
      setOcrRegion(null);
      setCodecError(false);
      setMessage("Berkas siap. Pilih analisis untuk memprosesnya.");
    } catch (error) {
      URL.revokeObjectURL(url);
      if (id === sequence.current) {
        setPhase("error");
        setMessage(
          error instanceof Error ? error.message : "Berkas tidak dapat dibuka.",
        );
      }
    } finally {
      if (id === sequence.current) setPreparing(false);
    }
  }
  function loadExample() {
    cancel(false);
    clear();
    if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
    objectUrl.current = null;
    setSource(engine === "research" ? PLATE_EXAMPLE : EXAMPLE);
    setOcrRegion(null);
    setMessage("Foto contoh siap dianalisis.");
  }
  async function run() {
    if (!source) {
      setPhase("error");
      setMessage("Pilih berkas terlebih dahulu.");
      return;
    }
    if (source.duration && source.duration > 120) {
      setPhase("error");
      setMessage("Video melebihi 2 menit. Potong video sebelum dianalisis.");
      return;
    }
    const id = ++sequence.current,
      nextController = new AbortController();
    controller.current = nextController;
    setPhase("loading");
    setPhotoResult(null);
    setVideoResult(null);
    setProgress(null);
    setSelected(0);
    setMessage("Membuka berkas…");
    const signal = nextController.signal;
    try {
      const file =
        source.file ??
        (await fetch(source.url, { signal }).then((response) => {
          if (!response.ok)
            throw new Error(
              "Foto contoh belum dapat dimuat. Muat ulang lalu coba lagi.",
            );
          return response.blob();
        }));
      if (!file)
        throw new Error(
          "Berkas kosong atau tidak dapat dibaca. Pilih berkas lain.",
        );
      if (signal.aborted) return;
      if (kind === "photo" && engine === "research" && ocrMode === "browser") {
        const result = await readPlatesInBrowser(file, {
          signal,
          region: ocrRegion,
          onStatus: (status) => {
            if (id === sequence.current) setMessage(status);
          },
        });
        if (id !== sequence.current) return;
        setPhotoResult(result);
        const plates = result.objects.filter((object) => object.plate).length;
        setMessage(
          (result.limited ? "Enam kendaraan teratas diperiksa. " : "") +
            (plates
              ? `${plates} nomor pelat terbaca. Periksa kembali huruf dan angkanya pada foto sebelum mencocokkan.`
              : "Nomor pelat belum terbaca lengkap. Pilih area pelat yang lebih dekat, pastikan tajam dan terang, lalu coba lagi."),
        );
      } else if (kind === "photo" && engine !== "research") {
        const result = await analyze(file, engine, {
          // Retain candidates so changing the display threshold does not rerun inference.
          scoreThreshold: MIN_DETECTION_THRESHOLD,
          onStatus: (status) => {
            if (id === sequence.current)
              setMessage(
                status === "loading"
                  ? "Memuat model ke browser…"
                  : "Menganalisis kendaraan…",
              );
          },
        });
        if (id !== sequence.current) return;
        const objects: Vehicle[] =
          engine === "classification"
            ? (result.scores ?? [])
            : (result.detections ?? []).map((item) => ({
                ...item,
                box: item.box.map(
                  (value, index) =>
                    value * (index % 2 ? result.height : result.width),
                ) as Box,
              }));
        setPhotoResult({ width: result.width, height: result.height, objects });
        if (engine === "classification")
          setMessage(
            `Prediksi utama: ${VEHICLE_LABELS[objects[0]?.label ?? "unknown"]}.`,
          );
      } else {
        const data = new FormData();
        data.append("file", file, source.file?.name ?? "contoh.jpg");
        data.append("kind", kind);
        data.append("sample_fps", sampleFps);
        setMessage("Mengirim berkas ke server riset…");
        const created = await api<{ id: string }>("/analyze", {
          method: "POST",
          body: data,
          signal,
        });
        jobId.current = created.id;
        let job: Job;
        for (;;) {
          job = await api<Job>(`/jobs/${created.id}`, { signal });
          if (id !== sequence.current) return;
          setMessage(job.message);
          setProgress(job.progress ?? null);
          if (["done", "error", "cancelled"].includes(job.state)) break;
          await pause(700, signal);
        }
        jobId.current = null;
        if (job.state !== "done" || !job.result) throw new Error(job.message);
        if (kind === "video") {
          const result = job.result as VideoResult;
          setVideoResult(result);
          setTime(0);
          setMessage(
            `${result.tracks.length} ID track · ${result.frames.length} frame sampel · ${result.sample_fps.toFixed(1)} sampel/detik.`,
          );
        } else {
          const result = job.result as PhotoResult;
          setPhotoResult(result);
          setMessage(
            `${result.objects.length} temuan · ${result.objects.filter((item) => item.plate).length} kandidat NRKB${result.limited ? " · 12 kendaraan teratas" : ""}.`,
          );
        }
      }
      setPhase("done");
    } catch (error) {
      if (id !== sequence.current || signal.aborted) return;
      jobId.current = null;
      setPhase("error");
      setMessage(
        error instanceof Error
          ? error.message
          : "Analisis belum berhasil. Coba lagi.",
      );
    }
  }
  const frame = useMemo(() => {
    if (!videoResult?.frames.length) return null;
    const current =
      videoResult.frames.findLast((item) => item.timestamp <= time + 0.02) ??
      videoResult.frames[0];
    return Math.abs(time - current.timestamp) <= 0.15 ? current : null;
  }, [videoResult, time]);
  const objects = useMemo(() => {
    if (kind !== "photo") return frame?.objects ?? [];
    const candidates = photoResult?.objects ?? [];
    return engine === "detection"
      ? candidates.filter((item) => (item.score ?? 0) >= detectionThreshold)
      : candidates;
  }, [kind, frame, photoResult, engine, detectionThreshold]);
  function frameFor(track: Track) {
    return (
      videoResult?.frames.find((item) =>
        item.objects.some(
          (vehicle) =>
            vehicle.track_id === track.id &&
            vehicle.plate?.nrkb === track.consensus?.nrkb,
        ),
      ) ??
      videoResult?.frames.find((item) =>
        item.objects.some((vehicle) => vehicle.track_id === track.id),
      )
    );
  }
  function setDimensions(width: number, height: number, duration?: number) {
    setSource((current) =>
      current ? { ...current, width, height, duration } : current,
    );
    if (duration && duration > 120) {
      cancel(false);
      setPhase("error");
      setMessage("Video melebihi 2 menit. Potong video sebelum dianalisis.");
    }
  }
  function exportResults() {
    downloadFile(
      JSON.stringify(
        {
          source: "Lajur research",
          kind,
          engine: kind === "video" ? "research" : engine,
          ...(kind === "photo" && engine === "research"
            ? { ocr_mode: ocrMode, selected_region: ocrRegion }
            : {}),
          ...(kind === "photo" && engine === "detection"
            ? { detection_threshold: detectionThreshold }
            : {}),
          verification_source: "synthetic",
          result:
            videoResult ?? (photoResult ? { ...photoResult, objects } : null),
        },
        null,
        2,
      ),
      "lajur-hasil.json",
    );
  }
  return {
    source,
    engine,
    detectionThreshold,
    changeDetectionThreshold,
    ocrMode,
    ocrRegion,
    changeOcrMode,
    changeOcrRegion,
    phase,
    message:
      kind === "photo" &&
      engine === "detection" &&
      phase === "done" &&
      photoResult
        ? `${objects.length} kandidat kendaraan dengan skor minimal ${Math.round(detectionThreshold * 100)}%.`
        : message,
    photoResult,
    videoResult,
    progress,
    selected,
    setSelected,
    sampleFps,
    setSampleFps,
    time,
    setTime,
    codecError,
    setCodecError,
    preparing,
    objects,
    frame,
    selectedVehicle: objects[selected],
    busy: phase === "loading",
    acceptFile,
    loadExample,
    run,
    cancel,
    changeEngine,
    frameFor,
    setDimensions,
    exportResults,
  };
}

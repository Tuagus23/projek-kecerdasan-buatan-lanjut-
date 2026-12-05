export type VehicleType = "bus" | "car" | "motorbike" | "truck" | "unknown";
export type Engine = "detection" | "research" | "classification";
export type BrowserMode = Exclude<Engine, "research">;
export type Box = [number, number, number, number];
export type Attribute = { label: string; confidence: number };
export type Consensus = { nrkb: string; count: number; share: number };
export type Plate = {
  nrkb: string;
  confidence: number;
  raw?: string;
  box?: Box;
  detector_confidence?: number | null;
  method?: string;
  evidence?: string;
  valid?: boolean;
};
export type Vehicle = {
  label: VehicleType;
  score: number | null;
  box?: Box;
  track_id?: number;
  plate?: Plate | null;
  attributes?: Partial<Record<"make" | "model" | "color", Attribute>>;
  consensus?: Consensus;
};
export type Frame = {
  timestamp: number;
  width: number;
  height: number;
  objects: Vehicle[];
};
export type Track = {
  id: number;
  label: VehicleType;
  first_seen: number;
  last_seen: number;
  observations: number;
  consensus?: Consensus;
};
export type PhotoResult = {
  width: number;
  height: number;
  objects: Vehicle[];
  latency_ms?: number;
  limited?: boolean;
  ocr?: {
    engine: "tesseract-browser";
    scope: "selected-region" | "detected-vehicles";
    inspected: number;
  };
};
export type VideoResult = {
  frames: Frame[];
  tracks: Track[];
  duration: number;
  sample_fps: number;
};
export type BrowserResult = {
  mode: BrowserMode;
  width: number;
  height: number;
  detections?: Array<Vehicle & { box: Box }>;
  scores?: Array<Vehicle & { score: number }>;
};
export type InferenceRequest = {
  id: number;
  mode: BrowserMode;
  width: number;
  height: number;
  pixels: Float32Array;
  scoreThreshold?: number;
};
export type InferenceResponse = {
  id: number;
  status?: "loading" | "analyzing";
  error?: string;
  result?: BrowserResult;
};
export type ResearchHealth = {
  status: string;
  device: string;
  official_connected: boolean;
};
export type ResearchModels = {
  checkpoints: Array<{ id: string; ready: boolean; filename: string }>;
  dataset?: { vehicle_archive: boolean; bali_annotated: boolean };
};
export type AdminRecord = {
  make: string;
  model: string;
  vehicle_type: VehicleType;
  color: string;
  annual_tax_status: string;
  annual_tax_due: string;
  annual_validation_status: string;
  annual_validation_until: string;
  stnk_status: string;
  stnk_valid_until: string;
};
export type Verification = {
  decision: "MATCH" | "REVIEW" | "NO_MATCH";
  reason: string;
  record?: AdminRecord | null;
  mismatches: string[];
  source?: "NEON_SYNTHETIC_DATABASE";
  official?: false;
};
export type DatabaseHealth = {
  status: "connected";
  provider: "neon";
  data_source: "synthetic";
  records: number;
  official_connected: false;
};
export type JobProgress = {
  timestamp: number;
  duration: number;
  samples: number;
};
export type Job = {
  id: string;
  state: "queued" | "running" | "done" | "error" | "cancelled";
  message: string;
  progress?: JobProgress;
  result?: PhotoResult | VideoResult;
};
export const VEHICLE_LABELS: Record<VehicleType, string> = {
  bus: "Bus",
  car: "Mobil",
  motorbike: "Motor",
  truck: "Truk",
  unknown: "Belum teridentifikasi",
};
export const COLOR_LABELS: Record<string, string> = {
  white: "Putih",
  black: "Hitam",
  blue: "Biru",
  silver: "Perak",
  red: "Merah",
  unknown: "Belum diketahui",
};
export const percentage = (value?: number | null) =>
  value == null
    ? "Belum tersedia"
    : new Intl.NumberFormat("id-ID", {
        style: "percent",
        maximumFractionDigits: 1,
      }).format(value);
export const timecode = (seconds: number) =>
  `${Math.floor(seconds / 60)}:${Math.floor(seconds % 60)
    .toString()
    .padStart(2, "0")}`;

export type VehicleType = "bus" | "car" | "motorbike" | "truck" | "unknown";
export type Engine = "detection" | "research" | "classification";
export type BrowserMode = Exclude<Engine, "research">;
export type Box = [number, number, number, number];
export type Attribute = { label: string; confidence: number };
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
  plate?: Plate | null;
  attributes?: Partial<Record<"make" | "model" | "color", Attribute>>;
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
export type Job = {
  id: string;
  state: "queued" | "running" | "done" | "error" | "cancelled";
  message: string;
  result?: PhotoResult;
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

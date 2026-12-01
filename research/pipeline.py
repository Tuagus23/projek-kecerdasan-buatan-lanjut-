import base64
import io
import re
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image

from research.attributes import AttributeRecognizer
from research.tracking import TemporalTracker
from research.verification import VerificationService, plate_syntax
from vehicle_detection import build_detector, detect_vehicles


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts" / "research"


def encode_crop(image):
    image = image.copy()
    image.thumbnail((360, 140))
    stream = io.BytesIO()
    image.save(stream, format="JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(stream.getvalue()).decode("ascii")


class ResearchPipeline:
    def __init__(self):
        self.detector = None
        self.reader = None
        self.attributes = None
        self.plate_detector = None
        self.verification = VerificationService()
        self._attribute_signature = None
        self._plate_signature = None

    def load(self, progress=lambda _: None):
        torch.set_num_threads(4)
        if self.detector is None:
            progress("Memuat detektor kendaraan…")
            self.detector = build_detector()
        if self.reader is None:
            progress("Memuat model OCR. Unduhan pertama dapat memerlukan beberapa menit…")
            import easyocr
            self.reader = easyocr.Reader(["en"], gpu=torch.cuda.is_available(), verbose=False)
        attribute_file = ARTIFACTS / "attributes.pt"
        signature = attribute_file.stat().st_mtime_ns if attribute_file.exists() else None
        if signature != self._attribute_signature:
            self.attributes = AttributeRecognizer(attribute_file) if signature else None
            self._attribute_signature = signature
        plate_file = ARTIFACTS / "plate_detector.pt"
        signature = plate_file.stat().st_mtime_ns if plate_file.exists() else None
        if signature != self._plate_signature:
            from research.training import load_plate_detector
            self.plate_detector = load_plate_detector(plate_file) if signature else None
            self._plate_signature = signature

    def read_plate(self, crop):
        regions = [(0, 0, crop.width, crop.height, None)]
        if self.plate_detector is not None:
            from torchvision.transforms.functional import to_tensor
            with torch.inference_mode():
                prediction = self.plate_detector([to_tensor(crop)])[0]
            regions = [(*box, score) for box, score in zip(prediction["boxes"].tolist(), prediction["scores"].tolist()) if score >= 0.5][:3]
        candidates = []
        for left, top, right, bottom, plate_score in regions:
            plate_image = crop.crop((left, top, right, bottom))
            if min(plate_image.size) < 8:
                continue
            scale = min(3.0, 1600 / max(plate_image.size))
            ocr_image = plate_image.resize((max(1, round(plate_image.width * scale)), max(1, round(plate_image.height * scale))))
            readings = self.reader.readtext(np.array(ocr_image), allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ",
                                           paragraph=False, width_ths=1.5, canvas_size=1600, workers=0)
            for index in range(len(readings)):
                for length in (1, 2, 3):
                    subset = readings[index:index + length]
                    if len(subset) != length:
                        continue
                    heights = [max(p[1] for p in entry[0]) - min(p[1] for p in entry[0]) for entry in subset]
                    centers = [sum(p[1] for p in entry[0]) / 4 for entry in subset]
                    if max(centers) - min(centers) > max(heights, default=0) * 2.5:
                        continue
                    raw = " ".join(entry[1] for entry in subset)
                    syntax = plate_syntax(raw)
                    if not syntax["valid"]:
                        continue
                    xs = [float(p[0]) / scale + left for entry in subset for p in entry[0]]
                    ys = [float(p[1]) / scale + top for entry in subset for p in entry[0]]
                    box = [min(xs), min(ys), max(xs), max(ys)]
                    confidence = float(min(entry[2] for entry in subset))
                    candidates.append({**syntax, "raw": raw, "confidence": confidence,
                                       "detector_confidence": plate_score, "box": box,
                                       "method": "TNKB CNN + EasyOCR" if plate_score is not None else "CRAFT + EasyOCR (baseline teks)",
                                       "evidence": encode_crop(crop.crop(box))})
        candidates.sort(key=lambda item: (item["bali"], item["confidence"]), reverse=True)
        return candidates[0] if candidates else None

    def image(self, photo, progress=lambda _: None):
        started = time.perf_counter()
        self.load(progress)
        progress("Mendeteksi kendaraan dan membaca pelat…")
        detected = detect_vehicles(self.detector, photo)
        objects = []
        for number, detection in enumerate(detected[:12], 1):
            progress(f"Membaca kendaraan {number}/{min(12, len(detected))}…")
            crop = photo.crop(detection.box)
            attributes = self.attributes.predict(crop) if self.attributes else {}
            plate = self.read_plate(crop)
            item = {"label": detection.label, "score": detection.score, "box": list(detection.box),
                    "attributes": attributes, "plate": plate}
            observed = {"vehicle_type": detection.label, **{k: v["label"] for k, v in attributes.items()}}
            item["verification"] = self.verification.verify(
                plate["nrkb"] if plate else "", confidence=plate["confidence"] if plate else None,
                vehicle_confidence=detection.score, plate_confidence=plate["detector_confidence"] if plate else None,
                observed=observed)
            objects.append(item)
        if not detected:
            plate = self.read_plate(photo)
            if plate:
                objects.append({"label": "unknown", "score": None, "box": [0, 0, photo.width, photo.height],
                                "attributes": {}, "plate": plate,
                                "verification": self.verification.verify(plate["nrkb"], confidence=plate["confidence"])})
        return {"width": photo.width, "height": photo.height, "objects": objects,
                "detected_total": len(detected), "limited": len(detected) > 12,
                "latency_ms": round((time.perf_counter() - started) * 1000),
                "models": {"vehicle": "SSDLite320 COCO", "ocr": "EasyOCR CRAFT + CRNN",
                           "plate": "TNKB fine-tuned" if self.plate_detector else "text baseline",
                           "attributes": "MobileNetV3 multi-task" if self.attributes else "not trained"}}

    def video(self, path, *, sample_fps=1.0, progress=lambda _: None, on_frame=lambda _: None,
              cancelled=lambda: False, max_seconds=120):
        import cv2
        capture = cv2.VideoCapture(str(path))
        try:
            fps = capture.get(cv2.CAP_PROP_FPS)
            total = capture.get(cv2.CAP_PROP_FRAME_COUNT)
            if not capture.isOpened() or not np.isfinite(fps) or fps <= 0 or total <= 0:
                raise ValueError("Video tidak dapat dibaca. Gunakan MP4, MOV, atau WebM dengan codec yang didukung OpenCV.")
            duration = total / fps
            if duration > max_seconds:
                raise ValueError(f"Video berdurasi {duration:.1f} detik. Batas analisis ini {max_seconds} detik.")
            tracker = TemporalTracker(max_age=max(2.0, 2.5 / sample_fps))
            interval = max(1, round(fps / sample_fps))
            frames = []
            index = 0
            while True:
                if cancelled():
                    return {"cancelled": True, "frames": frames, "tracks": tracker.summary(), "duration": duration}
                ok, frame = capture.read()
                if not ok:
                    break
                if index % interval == 0:
                    timestamp = index / fps
                    result = self.image(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)), progress)
                    tracker.update(result["objects"], timestamp)
                    result.update(timestamp=round(timestamp, 3), frame_index=index)
                    frames.append(result)
                    on_frame({"timestamp": timestamp, "duration": duration, "samples": len(frames),
                              "track_count": len(tracker.tracks)})
                index += 1
            if not frames:
                raise ValueError("Tidak ada frame video yang dapat dianalisis.")
            return {"frames": frames, "tracks": tracker.summary(), "duration": duration,
                    "sample_fps": fps / interval, "source_fps": fps,
                    "tracker": "IoU + Hungarian baseline", "cancelled": False}
        finally:
            capture.release()

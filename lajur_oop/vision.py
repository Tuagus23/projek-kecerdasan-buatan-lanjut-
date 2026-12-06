"""Deteksi kendaraan, pembacaan pelat, dan penyatuan hasil analisis foto."""

import base64
import io
import time
from typing import ClassVar

import numpy as np
import torch
from PIL import ImageDraw
from torchvision.models.detection import (
    SSDLite320_MobileNet_V3_Large_Weights,
    ssdlite320_mobilenet_v3_large,
)
from torchvision.transforms.functional import to_tensor

from .verification import SyntheticVerifier, plate_syntax


def encode_image(photo):
    photo = photo.copy()
    photo.thumbnail((480, 200))
    stream = io.BytesIO()
    photo.save(stream, format="JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(stream.getvalue()).decode(
        "ascii"
    )


class VehicleDetector:
    """Detektor COCO empat kelas; bobot baru dimuat saat predict dipanggil."""

    LABELS: ClassVar[dict[int, str]] = {3: "car", 4: "motorbike", 6: "bus", 8: "truck"}

    def __init__(self, threshold=0.5, device="cpu"):
        if not 0 < threshold <= 1:
            raise ValueError("Threshold harus berada pada 0 < nilai <= 1.")
        self.threshold = threshold
        self.device = torch.device(device)
        self.model = None

    @torch.inference_mode()
    def predict(self, photo):
        if self.model is None:
            self.model = (
                ssdlite320_mobilenet_v3_large(
                    weights=SSDLite320_MobileNet_V3_Large_Weights.DEFAULT
                )
                .to(self.device)
                .eval()
            )
        prediction = self.model([to_tensor(photo.convert("RGB")).to(self.device)])[0]
        objects = []
        for box, label, score in zip(
            prediction["boxes"], prediction["labels"], prediction["scores"]
        ):
            if int(label) in self.LABELS and float(score) >= self.threshold:
                bounds = box.cpu().tolist()
                bounds = [
                    max(0, bounds[0]),
                    max(0, bounds[1]),
                    min(photo.width, bounds[2]),
                    min(photo.height, bounds[3]),
                ]
                if bounds[0] < bounds[2] and bounds[1] < bounds[3]:
                    objects.append(
                        {
                            "label": self.LABELS[int(label)],
                            "score": float(score),
                            "box": bounds,
                        }
                    )
        return objects

    def draw(self, photo, objects):
        result = photo.copy()
        draw = ImageDraw.Draw(result)
        for item in objects:
            draw.rectangle(item["box"], outline="#15a080", width=3)
            draw.text(
                (item["box"][0] + 4, item["box"][1] + 4),
                f"{item['label']} {item['score']:.0%}",
                fill="#ffffff",
                stroke_width=2,
                stroke_fill="#173b33",
            )
        return result


class PlateReader:
    """OCR mengembalikan kandidat NRKB beserta skor, kotak, dan bukti crop."""

    def __init__(self, gpu=False, plate_detector=None):
        self.gpu = gpu
        self.reader = None
        self.plate_detector = plate_detector

    @torch.inference_mode()
    def _regions(self, photo):
        if self.plate_detector is None:
            return [(0, 0, photo.width, photo.height, None)]
        self.plate_detector.eval()
        device = next(self.plate_detector.parameters()).device
        prediction = self.plate_detector([to_tensor(photo).to(device)])[0]
        return [
            (*box.cpu().tolist(), float(score))
            for box, score in zip(prediction["boxes"], prediction["scores"])
            if float(score) >= 0.5
        ][:3]

    def read(self, photo):
        if self.reader is None:
            import easyocr

            self.reader = easyocr.Reader(["en"], gpu=self.gpu, verbose=False)
        candidates = []
        for left, top, right, bottom, detector_score in self._regions(photo):
            crop = photo.crop((left, top, right, bottom)).convert("RGB")
            if min(crop.size) < 8:
                continue
            scale = min(3.0, 1600 / max(crop.size))
            resized = crop.resize(
                (max(1, round(crop.width * scale)), max(1, round(crop.height * scale)))
            )
            readings = self.reader.readtext(
                np.array(resized),
                paragraph=False,
                workers=0,
                allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ",
                width_ths=1.5,
                canvas_size=1600,
            )
            for start in range(len(readings)):
                for length in (1, 2, 3):
                    parts = readings[start : start + length]
                    if len(parts) != length:
                        continue
                    centers = [
                        np.mean([point[1] for point in part[0]]) for part in parts
                    ]
                    heights = [
                        max(point[1] for point in part[0])
                        - min(point[1] for point in part[0])
                        for part in parts
                    ]
                    if max(centers) - min(centers) > max(heights) * 2.5:
                        continue
                    raw = " ".join(part[1] for part in parts)
                    syntax = plate_syntax(raw)
                    if not syntax["valid"]:
                        continue
                    xs = [
                        float(point[0]) / scale + left
                        for part in parts
                        for point in part[0]
                    ]
                    ys = [
                        float(point[1]) / scale + top
                        for part in parts
                        for point in part[0]
                    ]
                    box = [min(xs), min(ys), max(xs), max(ys)]
                    candidates.append(
                        {
                            **syntax,
                            "raw": raw,
                            "confidence": float(min(part[2] for part in parts)),
                            "box": box,
                            "detector_confidence": detector_score,
                            "method": "SSDLite pelat + EasyOCR"
                            if detector_score is not None
                            else "EasyOCR baseline teks",
                            "evidence": encode_image(photo.crop(box)),
                        }
                    )
        return max(
            candidates,
            key=lambda item: (item["bali"], item["confidence"]),
            default=None,
        )


class VehicleAnalyzer:
    """Composition: meminta deteksi/OCR/klasifikasi, kemudian menyatukan hasilnya."""

    def __init__(
        self,
        detector,
        plate_reader,
        classifier=None,
        attribute_model=None,
        verifier=None,
    ):
        self.detector = detector
        self.plate_reader = plate_reader
        self.classifier = classifier
        self.attribute_model = attribute_model
        self.verifier = verifier or SyntheticVerifier()

    def image(self, photo, limit=12):
        if limit < 1:
            raise ValueError("Batas kendaraan harus positif.")
        photo = photo.convert("RGB")
        started = time.perf_counter()
        detections = self.detector.predict(photo)
        objects = []
        for detection in detections[:limit]:
            crop = photo.crop(detection["box"])
            plate = self.plate_reader.read(crop)
            attributes = (
                self.attribute_model.predict(crop) if self.attribute_model else {}
            )
            observed = {
                "vehicle_type": detection["label"],
                **{key: value["label"] for key, value in attributes.items()},
            }
            objects.append(
                {
                    **detection,
                    "plate": plate,
                    "attributes": attributes,
                    "classification": self.classifier.predict(crop)
                    if self.classifier
                    else None,
                    "verification": self.verifier.verify(
                        plate["nrkb"] if plate else "",
                        ocr_score=plate["confidence"] if plate else None,
                        vehicle_score=detection["score"],
                        plate_score=plate["detector_confidence"] if plate else None,
                        observed=observed,
                    ),
                }
            )
        if not detections:
            plate = self.plate_reader.read(photo)
            if plate:
                objects.append(
                    {
                        "label": "unknown",
                        "score": None,
                        "box": [0, 0, photo.width, photo.height],
                        "source": "ocr_only",
                        "plate": plate,
                        "attributes": {},
                        "classification": None,
                        "verification": self.verifier.verify(
                            plate["nrkb"], ocr_score=plate["confidence"]
                        ),
                    }
                )
        return {
            "width": photo.width,
            "height": photo.height,
            "objects": objects,
            "detected_total": len(detections),
            "limited": len(detections) > limit,
            "latency_ms": round((time.perf_counter() - started) * 1000),
        }

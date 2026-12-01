from dataclasses import dataclass

import torch
from PIL import Image, ImageDraw, ImageFont
from torchvision.models.detection import (
    SSDLite320_MobileNet_V3_Large_Weights,
    ssdlite320_mobilenet_v3_large,
)


DETECTION_WEIGHTS = SSDLite320_MobileNet_V3_Large_Weights.COCO_V1
MIN_DETECTION_SCORE = 0.50
VEHICLE_LABELS = {
    DETECTION_WEIGHTS.meta["categories"].index(category): label
    for category, label in (("bus", "bus"), ("car", "car"), ("motorcycle", "motorbike"), ("truck", "truck"))
}


@dataclass(frozen=True)
class VehicleDetection:
    label: str
    score: float
    box: tuple[float, float, float, float]


def build_detector() -> torch.nn.Module:
    return ssdlite320_mobilenet_v3_large(weights=DETECTION_WEIGHTS).eval()


@torch.inference_mode()
def detect_vehicles(model: torch.nn.Module, photo: Image.Image) -> list[VehicleDetection]:
    # Cap the input before converting large photos to float tensors on the CPU.
    input_photo = photo.copy()
    input_photo.thumbnail((1600, 1600))
    scale_x = photo.width / input_photo.width
    scale_y = photo.height / input_photo.height
    prediction = model([DETECTION_WEIGHTS.transforms()(input_photo)])[0]
    detections = []
    for label_id, score, (left, top, right, bottom) in zip(
        prediction["labels"].tolist(),
        prediction["scores"].tolist(),
        prediction["boxes"].tolist(),
        strict=True,
    ):
        label = VEHICLE_LABELS.get(label_id)
        if label is not None and score >= MIN_DETECTION_SCORE:
            detections.append(VehicleDetection(label, score, (
                left * scale_x, top * scale_y, right * scale_x, bottom * scale_y,
            )))
    return sorted(detections, key=lambda item: item.score, reverse=True)


def draw_detections(
    photo: Image.Image,
    detections: list[VehicleDetection],
    class_labels: dict[str, str],
) -> Image.Image:
    preview = photo.copy()
    preview.thumbnail((900, 640))
    scale_x, scale_y = preview.width / photo.width, preview.height / photo.height
    draw = ImageDraw.Draw(preview)
    font = ImageFont.load_default(size=18)
    labels = []
    for number, detection in enumerate(detections, 1):
        left, top, right, bottom = detection.box
        box = (left * scale_x, top * scale_y, right * scale_x, bottom * scale_y)
        draw.rectangle(box, outline="#101014", width=5)
        draw.rectangle(box, outline="#ffd65b", width=2)
        labels.append((box[0], box[1], f"{number}. {class_labels[detection.label]}"))

    for left, top, label in reversed(labels):
        _, _, text_right, text_bottom = draw.textbbox((0, 0), label, font=font, anchor="lt")
        label_width, label_height = text_right + 12, text_bottom + 8
        x = max(0, min(left, preview.width - label_width))
        y = max(0, top - label_height)
        draw.rectangle((x, y, x + label_width, y + label_height), fill="#101014")
        draw.text((x + 6, y + 4), label, fill="white", font=font, anchor="lt")
    return preview

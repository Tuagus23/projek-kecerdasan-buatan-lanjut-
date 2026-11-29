from collections.abc import Mapping
from pathlib import Path

import torch
from PIL import Image, ImageOps
from torch import nn
from torchvision import transforms
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

from vehicle_data import CLASSES


ARCHITECTURES = ("cnn", "mobilenet_v3_small")
MOBILENET_WEIGHTS = MobileNet_V3_Small_Weights.IMAGENET1K_V1
CHECKPOINT_VERSION = 1


class VehicleClassifierCNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv1 = nn.Conv2d(3, 32, kernel_size=3, padding=1)
        self.bn1 = nn.BatchNorm2d(32)
        self.pool1 = nn.MaxPool2d(2)
        self.conv2 = nn.Conv2d(32, 64, kernel_size=3, padding=1)
        self.bn2 = nn.BatchNorm2d(64)
        self.pool2 = nn.MaxPool2d(2)
        self.conv3 = nn.Conv2d(64, 128, kernel_size=3, padding=1)
        self.bn3 = nn.BatchNorm2d(128)
        self.pool3 = nn.MaxPool2d(2)
        self.adaptive_pool = nn.AdaptiveAvgPool2d((7, 7))
        self.fc1 = nn.Linear(128 * 7 * 7, 128)
        self.dropout = nn.Dropout(0.5)
        self.fc2 = nn.Linear(128, len(CLASSES))

    def forward(self, inputs):
        inputs = self.pool1(self.bn1(self.conv1(inputs)).relu())
        inputs = self.pool2(self.bn2(self.conv2(inputs)).relu())
        inputs = self.pool3(self.bn3(self.conv3(inputs)).relu())
        inputs = self.adaptive_pool(inputs).flatten(1)
        return self.fc2(self.dropout(self.fc1(inputs).relu()))


def build_model(architecture: str, *, pretrained: bool = False) -> nn.Module:
    if architecture == "cnn":
        return VehicleClassifierCNN()
    if architecture == "mobilenet_v3_small":
        model = mobilenet_v3_small(weights=MOBILENET_WEIGHTS if pretrained else None)
        final_layer = model.classifier[-1]
        model.classifier[-1] = nn.Linear(final_layer.in_features, len(CLASSES))
        return model
    raise ValueError(f"Arsitektur tidak dikenal: {architecture}")


def inference_transform(architecture: str):
    if architecture == "cnn":
        return transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225)),
        ])
    if architecture == "mobilenet_v3_small":
        return MOBILENET_WEIGHTS.transforms()
    raise ValueError(f"Arsitektur tidak dikenal: {architecture}")


def training_transform(architecture: str):
    return transforms.Compose([
        transforms.RandomRotation(15),
        transforms.RandomHorizontalFlip(),
        transforms.ColorJitter(brightness=0.2, contrast=0.2),
        inference_transform(architecture),
    ])


def load_rgb(source) -> Image.Image:
    with Image.open(source) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def load_checkpoint(path: Path, device: str | torch.device = "cpu") -> tuple[nn.Module, dict]:
    payload = torch.load(path, map_location="cpu", weights_only=True)
    if not isinstance(payload, Mapping):
        raise ValueError("Format checkpoint tidak dikenali.")
    if "model_state" in payload:
        if payload.get("version") != CHECKPOINT_VERSION:
            raise ValueError("Versi checkpoint tidak didukung.")
        if payload.get("classes") != list(CLASSES):
            raise ValueError("Urutan kelas pada checkpoint tidak cocok.")
        metadata = {key: value for key, value in payload.items() if key != "model_state"}
        state = payload["model_state"]
    elif "conv1.weight" in payload and "fc2.weight" in payload:
        # Notebook lama menyimpan state_dict CNN tanpa metadata.
        metadata = {"architecture": "cnn", "classes": list(CLASSES), "legacy": True}
        state = payload
    else:
        raise ValueError("Format checkpoint tidak dikenali.")

    model = build_model(metadata.get("architecture"))
    model.load_state_dict(state)
    return model.to(device).eval(), metadata

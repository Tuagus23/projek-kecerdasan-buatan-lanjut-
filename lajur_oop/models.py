"""Arsitektur model dan format checkpoint milik implementasi baru."""

import tempfile
from pathlib import Path

import torch
from torch import nn
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

from .data import CLASSES, image_transform


def save_checkpoint(payload, destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        temporary = Path(directory) / "checkpoint.pt"
        torch.save(payload, temporary)
        temporary.replace(destination)


class VehicleCNN(nn.Module):
    """CNN sederhana: ekstraksi pola gambar, pooling, lalu tiga skor kelas."""

    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 16, 3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(16, 32, 3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, 3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 128, 3, padding=1),
            nn.ReLU(),
            nn.AdaptiveAvgPool2d(1),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(), nn.Dropout(0.2), nn.Linear(128, len(CLASSES))
        )

    def forward(self, images):
        return self.classifier(self.features(images))


class VehicleClassifier(nn.Module):
    """Antarmuka yang sama untuk CNN baru dan MobileNetV3 Small."""

    def __init__(self, architecture="cnn", pretrained=False):
        super().__init__()
        if architecture not in ("cnn", "mobilenet_v3_small"):
            raise ValueError("Arsitektur harus cnn atau mobilenet_v3_small.")
        self.architecture = architecture
        self.pretrained = bool(pretrained and architecture == "mobilenet_v3_small")
        if architecture == "cnn":
            self.network = VehicleCNN()
        else:
            weights = MobileNet_V3_Small_Weights.DEFAULT if self.pretrained else None
            self.network = mobilenet_v3_small(weights=weights)
            inputs = self.network.classifier[-1].in_features
            self.network.classifier[-1] = nn.Linear(inputs, len(CLASSES))

    def forward(self, images):
        return self.network(images)

    @torch.inference_mode()
    def predict(self, photo):
        self.eval()
        device = next(self.parameters()).device
        tensor = image_transform()(photo.convert("RGB")).unsqueeze(0).to(device)
        probabilities = self(tensor).softmax(1)[0].cpu()
        index = int(probabilities.argmax())
        return {
            "label": CLASSES[index],
            "confidence": float(probabilities[index]),
            "probabilities": dict(zip(CLASSES, probabilities.tolist())),
        }

    @classmethod
    def load(cls, path, device="cpu", fingerprint=None):
        payload = torch.load(path, map_location="cpu", weights_only=True)
        if payload.get("kind") != "lajur_oop_classifier" or payload.get("version") != 1:
            raise ValueError("Gunakan checkpoint dari implementasi OOP baru ini.")
        if payload["classes"] != list(CLASSES):
            raise ValueError("Urutan kelas checkpoint berbeda.")
        if fingerprint and payload["manifest_sha256"] != fingerprint:
            raise ValueError("Checkpoint dilatih dengan manifest yang berbeda.")
        model = cls(payload["architecture"])
        model.load_state_dict(payload["model_state"])
        return model.to(device).eval(), payload

    def export_onnx(self, destination):
        self.cpu().eval()
        torch.onnx.export(
            self,
            torch.zeros(1, 3, 224, 224),
            str(destination),
            input_names=["images"],
            output_names=["logits"],
            dynamic_axes={"images": {0: "batch"}, "logits": {0: "batch"}},
            opset_version=17,
            dynamo=False,
        )
        return Path(destination)

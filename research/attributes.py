from pathlib import Path

import torch
from torch import nn
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small


HEADS = ("make", "model", "color")


class AttributeCNN(nn.Module):
    def __init__(self, vocabulary, pretrained=False):
        super().__init__()
        backbone = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.DEFAULT if pretrained else None)
        self.features = backbone.features
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.heads = nn.ModuleDict({name: nn.Sequential(nn.Dropout(0.2), nn.Linear(576, len(labels)))
                                    for name, labels in vocabulary.items()})

    def forward(self, image):
        features = self.pool(self.features(image)).flatten(1)
        return {name: head(features) for name, head in self.heads.items()}


class AttributeRecognizer:
    def __init__(self, checkpoint: Path, threshold=0.75):
        payload = torch.load(checkpoint, map_location="cpu", weights_only=True)
        if payload.get("kind") != "attributes" or payload.get("version") != 1:
            raise ValueError("Checkpoint atribut tidak didukung.")
        self.vocabulary = payload["vocabulary"]
        self.model = AttributeCNN(self.vocabulary).eval()
        self.model.load_state_dict(payload["model_state"])
        self.transform = MobileNet_V3_Small_Weights.DEFAULT.transforms()
        self.threshold = threshold

    @torch.inference_mode()
    def predict(self, image):
        logits = self.model(self.transform(image).unsqueeze(0))
        result = {}
        for name, values in logits.items():
            confidence, index = values.softmax(-1)[0].max(0)
            result[name] = {"label": self.vocabulary[name][index.item()] if confidence >= self.threshold else "unknown",
                            "confidence": confidence.item(), "method": "CNN"}
        return result

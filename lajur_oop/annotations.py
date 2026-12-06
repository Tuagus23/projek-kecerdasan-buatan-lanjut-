"""Fitur lanjutan yang hanya berjalan jika dataset Bali beranotasi tersedia."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import classification_report, f1_score
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small
from torchvision.models.detection import (
    SSDLite320_MobileNet_V3_Large_Weights,
    ssdlite320_mobilenet_v3_large,
)
from torchvision.transforms.functional import to_tensor

from .benchmarks import DetectionBenchmark
from .data import file_hash, image_path, image_transform, open_rgb, split_by_group
from .models import save_checkpoint


class AnnotationData:
    """Membaca satu kendaraan per baris JSONL dan mengunci split berdasarkan sumber."""

    def __init__(self, root, annotations):
        self.root = Path(root).resolve()
        self.rows = [
            json.loads(line)
            for line in Path(annotations).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if not self.rows:
            raise ValueError("Anotasi kosong.")
        image_groups = {}
        for row in self.rows:
            if not isinstance(row.get("group"), str) or not row["group"].strip():
                raise ValueError("Setiap kendaraan memerlukan group sumber/sesi.")
            path = image_path(self.root, row["path"])
            from PIL import Image

            with Image.open(path) as source:
                source.verify()
            with Image.open(path) as source:
                if source.getexif().get(274, 1) != 1:
                    raise ValueError(
                        "Normalisasi orientasi EXIF sebelum memberi anotasi."
                    )
                width, height = source.size
            for key in ("vehicle_bbox", "plate_bbox"):
                box = row.get(key)
                if box is not None and (
                    len(box) != 4
                    or not np.isfinite(box).all()
                    or not (
                        0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height
                    )
                ):
                    raise ValueError(
                        f"{key} harus berupa [x1,y1,x2,y2] dalam piksel asli."
                    )
            if (
                row["path"] in image_groups
                and image_groups[row["path"]] != row["group"]
            ):
                raise ValueError(
                    "Semua kendaraan di gambar yang sama harus memiliki group yang sama."
                )
            image_groups[row["path"]] = row["group"]
            actual_hash = file_hash(path)
            if row.get("sha256", actual_hash) != actual_hash:
                raise ValueError(f"Gambar berubah sejak anotasi dikunci: {row['path']}")
            row["sha256"] = actual_hash

    def prepare(self, destination, seed=42):
        self.rows = split_by_group(self.rows, seed, ratios=(0.7, 0.15, 0.15))
        destination = Path(destination)
        text = "\n".join(json.dumps(row, sort_keys=True) for row in self.rows) + "\n"
        if destination.exists() and destination.read_text(encoding="utf-8") != text:
            raise ValueError(
                "Manifest anotasi sudah ada dan berbeda; gunakan folder hasil baru."
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8")
        self.fingerprint = file_hash(destination)
        return self

    def split(self, name):
        rows = [row for row in self.rows if row.get("split") == name]
        if not rows:
            raise ValueError(f"Split anotasi {name} kosong.")
        return rows

    def check_external(self, training_data):
        for key in ("sha256", "group"):
            overlap = {row[key] for row in self.rows} & {
                row[key] for row in training_data.rows
            }
            if overlap:
                raise ValueError(f"Data eksternal bertumpang tindih pada {key}.")


class AttributeDataset(Dataset):
    def __init__(self, root, rows, vocabulary, training=False):
        self.root, self.rows, self.vocabulary = root, rows, vocabulary
        self.transform = image_transform(training)

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        photo = open_rgb(image_path(self.root, row["path"]))
        if row.get("vehicle_bbox"):
            photo = photo.crop(row["vehicle_bbox"])
        labels = {
            head: values.index(row[head])
            if row.get(head) in values
            else (-2 if row.get(head) else -1)
            for head, values in self.vocabulary.items()
        }
        return self.transform(photo), labels


class AttributeClassifier(nn.Module):
    """Backbone bersama dengan satu head untuk setiap atribut yang dilatih."""

    def __init__(self, vocabulary, pretrained=False):
        super().__init__()
        self.vocabulary = vocabulary
        backbone = mobilenet_v3_small(
            weights=MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
        )
        self.features = backbone.features
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.heads = nn.ModuleDict(
            {head: nn.Linear(576, len(values)) for head, values in vocabulary.items()}
        )

    def forward(self, images):
        features = self.pool(self.features(images)).flatten(1)
        return {head: layer(features) for head, layer in self.heads.items()}

    @torch.inference_mode()
    def predict(self, photo, threshold=0.75):
        self.eval()
        image = image_transform()(photo).unsqueeze(0).to(next(self.parameters()).device)
        result = {}
        for head, logits in self(image).items():
            confidence, index = logits.softmax(1)[0].max(0)
            result[head] = {
                "label": self.vocabulary[head][int(index)]
                if float(confidence) >= threshold
                else "unknown",
                "confidence": float(confidence),
            }
        return result

    @classmethod
    def load(cls, path, device="cpu", fingerprint=None):
        payload = torch.load(path, map_location="cpu", weights_only=True)
        if payload.get("kind") != "lajur_oop_attributes" or payload.get("version") != 1:
            raise ValueError("Checkpoint atribut OOP tidak dikenali.")
        if fingerprint and payload["manifest_sha256"] != fingerprint:
            raise ValueError("Manifest atribut berbeda dari checkpoint.")
        model = cls(payload["vocabulary"])
        model.load_state_dict(payload["model_state"])
        return model.to(device).eval()


class AttributeTrainer:
    def __init__(self, data, config, heads=("make", "model", "color"), pretrained=True):
        self.data, self.config = data, config
        self.device = config.setup()
        self.vocabulary = {
            head: sorted({row[head] for row in data.split("train") if row.get(head)})
            for head in heads
        }
        if not heads or any(len(values) < 2 for values in self.vocabulary.values()):
            raise ValueError("Setiap head atribut memerlukan minimal dua kelas train.")
        for head, values in self.vocabulary.items():
            validation = [row[head] for row in data.split("val") if row.get(head)]
            if not validation or any(label not in values for label in validation):
                raise ValueError(
                    f"Label validation {head} harus ada dan dikenal dari train."
                )
        self.model = AttributeClassifier(self.vocabulary, pretrained).to(self.device)
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=0.0003)
        self.history = []
        self.output = Path(config.output) / ("attributes_" + "_".join(heads))
        self.output.mkdir(parents=True, exist_ok=True)

    def _loader(self, rows, training=False):
        return DataLoader(
            AttributeDataset(self.data.root, rows, self.vocabulary, training),
            batch_size=self.config.batch_size,
            shuffle=training,
            generator=torch.Generator().manual_seed(self.config.seed),
        )

    def _epoch(self, rows, training):
        self.model.train(training)
        actual = {head: [] for head in self.vocabulary}
        predicted = {head: [] for head in self.vocabulary}
        total_loss, steps = 0.0, 0
        with torch.set_grad_enabled(training):
            for images, targets in self._loader(rows, training):
                logits = self.model(images.to(self.device))
                losses = []
                for head in self.vocabulary:
                    labels = targets[head].to(self.device)
                    mask = labels >= 0
                    if mask.any():
                        losses.append(
                            nn.functional.cross_entropy(
                                logits[head][mask], labels[mask]
                            )
                        )
                        actual[head].extend(labels[mask].cpu().tolist())
                        predicted[head].extend(
                            logits[head][mask].detach().argmax(1).cpu().tolist()
                        )
                if not losses:
                    continue
                loss = torch.stack(losses).mean()
                if training:
                    self.optimizer.zero_grad(set_to_none=True)
                    loss.backward()
                    self.optimizer.step()
                total_loss += float(loss.detach())
                steps += 1
        if not steps:
            raise ValueError("Tidak ada label atribut yang dikenal pada split ini.")
        scores = [
            f1_score(
                actual[head],
                predicted[head],
                labels=range(len(values)),
                average="macro",
                zero_division=0,
            )
            for head, values in self.vocabulary.items()
            if actual[head]
        ]
        return {"loss": total_loss / steps, "macro_f1": float(np.mean(scores))}

    def fit(self):
        best, best_epoch = -1.0, 0
        checkpoint = self.output / "best.pt"
        for epoch in range(1, self.config.epochs + 1):
            train = self._epoch(self.data.split("train"), True)
            validation = self._epoch(self.data.split("val"), False)
            self.history.append(
                {
                    "epoch": epoch,
                    "train_loss": train["loss"],
                    **{f"val_{k}": v for k, v in validation.items()},
                }
            )
            print(
                f"Atribut epoch {epoch}: val F1={validation['macro_f1']:.4f}",
                flush=True,
            )
            if validation["macro_f1"] > best:
                best, best_epoch = validation["macro_f1"], epoch
                save_checkpoint(
                    {
                        "kind": "lajur_oop_attributes",
                        "version": 1,
                        "vocabulary": self.vocabulary,
                        "model_state": self.model.state_dict(),
                        "manifest_sha256": self.data.fingerprint,
                        "best_epoch": epoch,
                    },
                    checkpoint,
                )
            if epoch - best_epoch >= self.config.patience:
                break
        (self.output / "history.json").write_text(
            json.dumps(self.history, indent=2), encoding="utf-8"
        )
        self.model = AttributeClassifier.load(
            checkpoint, self.device, self.data.fingerprint
        )
        return checkpoint

    @torch.inference_mode()
    def evaluate(self, rows, root=None):
        self.model.eval()
        loader = DataLoader(
            AttributeDataset(root or self.data.root, rows, self.vocabulary),
            batch_size=self.config.batch_size,
        )
        actual, predicted = defaultdict(list), defaultdict(list)
        unknown, missing = defaultdict(int), defaultdict(int)
        for images, targets in loader:
            logits = self.model(images.to(self.device))
            for head, values in self.vocabulary.items():
                labels = targets[head]
                guesses = logits[head].argmax(1).cpu()
                for label, guess in zip(labels.tolist(), guesses.tolist()):
                    if label == -1:
                        missing[head] += 1
                        continue
                    actual[head].append(label if label >= 0 else len(values))
                    predicted[head].append(guess)
                    unknown[head] += int(label < 0)
        return {
            head: {
                "metrics": classification_report(
                    actual[head],
                    predicted[head],
                    labels=range(len(values) + 1),
                    target_names=[*values, "unseen_class"],
                    output_dict=True,
                    zero_division=0,
                ),
                "unseen_labels": unknown[head],
                "missing_labels": missing[head],
            }
            for head, values in self.vocabulary.items()
        }


class PlateDataset(Dataset):
    def __init__(self, root, rows):
        self.root = root
        grouped = defaultdict(list)
        for row in rows:
            grouped[row["path"]].append(row)
        self.images = list(grouped.items())

    def __len__(self):
        return len(self.images)

    def __getitem__(self, index):
        path, rows = self.images[index]
        photo = open_rgb(image_path(self.root, path))
        boxes = torch.tensor(
            [row["plate_bbox"] for row in rows if row.get("plate_bbox")],
            dtype=torch.float32,
        ).reshape(-1, 4)
        return to_tensor(photo), {
            "boxes": boxes,
            "labels": torch.ones(len(boxes), dtype=torch.int64),
        }


def detection_batch(batch):
    images, targets = zip(*batch)
    return list(images), list(targets)


class PlateTrainer:
    """Fine-tuning SSDLite dua kelas, memilih checkpoint dengan AP validation."""

    def __init__(self, data, config, pretrained=True):
        self.data, self.config = data, config
        self.device = config.setup()
        self.model = self.build(pretrained).to(self.device)
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=0.0001)
        self.output = Path(config.output) / "plate_detector"
        self.output.mkdir(parents=True, exist_ok=True)
        self.history = []
        for split in ("train", "val", "test"):
            if not any(row.get("plate_bbox") for row in data.split(split)):
                raise ValueError(f"Anotasi bbox pelat belum tersedia di {split}.")

    @staticmethod
    def build(pretrained=False):
        model = ssdlite320_mobilenet_v3_large(
            weights=None, weights_backbone=None, num_classes=2
        )
        if pretrained:
            coco = ssdlite320_mobilenet_v3_large(
                weights=SSDLite320_MobileNet_V3_Large_Weights.DEFAULT
            )
            state = {
                key: value
                for key, value in coco.state_dict().items()
                if not key.startswith("head.classification_head.")
            }
            model.load_state_dict(state, strict=False)
        return model

    def _loader(self, rows, root=None, training=False):
        return DataLoader(
            PlateDataset(root or self.data.root, rows),
            batch_size=self.config.batch_size,
            shuffle=training,
            collate_fn=detection_batch,
            generator=torch.Generator().manual_seed(self.config.seed),
        )

    @torch.inference_mode()
    def evaluate(self, rows, root=None):
        self.model.eval()
        records = []
        for images, targets in self._loader(rows, root):
            predictions = self.model([image.to(self.device) for image in images])
            for prediction, target in zip(predictions, targets):
                records.append(
                    {
                        "target_boxes": target["boxes"].tolist(),
                        "predicted_boxes": prediction["boxes"].cpu().tolist(),
                        "scores": prediction["scores"].cpu().tolist(),
                    }
                )
        return DetectionBenchmark().evaluate(records)

    def fit(self):
        best, best_epoch = -1.0, 0
        checkpoint = self.output / "best.pt"
        for epoch in range(1, self.config.epochs + 1):
            self.model.train()
            # Batch deteksi kecil membuat statistik BatchNorm tidak stabil.
            for layer in self.model.modules():
                if isinstance(layer, nn.BatchNorm2d):
                    layer.eval()
            losses = []
            for images, targets in self._loader(
                self.data.split("train"), training=True
            ):
                images = [image.to(self.device) for image in images]
                targets = [
                    {key: value.to(self.device) for key, value in target.items()}
                    for target in targets
                ]
                loss = sum(self.model(images, targets).values())
                if not torch.isfinite(loss):
                    raise ValueError(
                        "Loss detektor tidak terbatas; periksa bbox dan gambar."
                    )
                self.optimizer.zero_grad(set_to_none=True)
                loss.backward()
                self.optimizer.step()
                losses.append(float(loss.detach()))
            validation = self.evaluate(self.data.split("val"))
            score = validation["ap50_95"]
            self.history.append(
                {
                    "epoch": epoch,
                    "train_loss": float(np.mean(losses)),
                    "val_ap50_95": score,
                }
            )
            print(f"Pelat epoch {epoch}: val AP={score:.4f}", flush=True)
            if score > best:
                best, best_epoch = score, epoch
                save_checkpoint(
                    {
                        "kind": "lajur_oop_plate",
                        "version": 1,
                        "model_state": self.model.state_dict(),
                        "manifest_sha256": self.data.fingerprint,
                        "best_epoch": epoch,
                    },
                    checkpoint,
                )
            if epoch - best_epoch >= self.config.patience:
                break
        (self.output / "history.json").write_text(
            json.dumps(self.history, indent=2), encoding="utf-8"
        )
        self.model = self.load(checkpoint, self.device, self.data.fingerprint)
        return checkpoint

    @classmethod
    def load(cls, path, device="cpu", fingerprint=None):
        payload = torch.load(path, map_location="cpu", weights_only=True)
        if payload.get("kind") != "lajur_oop_plate" or payload.get("version") != 1:
            raise ValueError("Checkpoint pelat OOP tidak dikenali.")
        if fingerprint and payload["manifest_sha256"] != fingerprint:
            raise ValueError("Manifest pelat berbeda dari checkpoint.")
        model = cls.build()
        model.load_state_dict(payload["model_state"])
        return model.to(device).eval()

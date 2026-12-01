import argparse
import hashlib
import json
import random
import statistics
import time
from collections import defaultdict
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision.models import MobileNet_V3_Small_Weights
from torchvision.models.detection import ssdlite320_mobilenet_v3_large
from torchvision.transforms.functional import to_tensor

from experiment import atomic_checkpoint
from research.attributes import AttributeCNN, HEADS
from research.data import load_manifest, read_annotations, safe_image, split_annotations
from research.metrics import (
    classification_metrics,
    detection_metrics,
    OCRBenchmark,
)
from vehicle_detection import build_detector
from vehicle_model import load_rgb


def build_plate_detector(pretrained=False):
    model = ssdlite320_mobilenet_v3_large(
        weights=None, weights_backbone=None, num_classes=2
    )
    if pretrained:
        state = {
            key: value
            for key, value in build_detector().state_dict().items()
            if not key.startswith("head.classification_head.")
        }
        model.load_state_dict(state, strict=False)
    return model


def load_plate_detector(path):
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    if checkpoint.get("kind") != "plate_detector" or checkpoint.get("version") != 1:
        raise ValueError("Checkpoint detektor pelat tidak didukung.")
    model = build_plate_detector()
    model.load_state_dict(checkpoint["model_state"])
    return model.eval()


class AttributeImages(Dataset):
    def __init__(self, root, rows, vocabulary, training=False):
        self.root, self.rows, self.vocabulary = root, rows, vocabulary
        from torchvision import transforms

        operations = [transforms.RandomRotation(5)] if training else []
        self.transform = transforms.Compose(
            [*operations, MobileNet_V3_Small_Weights.DEFAULT.transforms()]
        )

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        photo = load_rgb(safe_image(self.root, row["path"]))
        if row.get("vehicle_bbox"):
            photo = photo.crop(row["vehicle_bbox"])
        labels = {
            name: values.index(row[name]) if row.get(name) in values else -1
            for name, values in self.vocabulary.items()
        }
        return self.transform(photo), labels


class PlateImages(Dataset):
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
        photo = load_rgb(safe_image(self.root, path))
        boxes = torch.tensor(
            [row["plate_bbox"] for row in rows if row.get("plate_bbox")],
            dtype=torch.float32,
        ).reshape(-1, 4)
        return to_tensor(photo), {
            "boxes": boxes,
            "labels": torch.ones(len(boxes), dtype=torch.int64),
            "image_id": torch.tensor(index),
        }


class AnnotatedVehicleTrainer:
    """Own the model, optimizer and validation state for attributes or plate detection."""

    def __init__(self, args):
        self.args = args
        if args.epochs < 1 or args.batch_size < 2:
            raise ValueError("Gunakan epochs >= 1 dan batch-size >= 2.")
        if args.output.exists():
            raise ValueError(
                "Direktori hasil sudah ada. Gunakan direktori baru untuk menjaga eksperimen sebelumnya."
            )
        rows = load_manifest(args.manifest, args.data)
        training = [row for row in rows if row["split"] == "train"]
        validation = [row for row in rows if row["split"] == "validation"]
        if not training or not validation:
            raise ValueError("Split train dan validation harus berisi data.")
        random.seed(args.seed)
        torch.manual_seed(args.seed)
        torch.set_num_threads(args.threads)
        device = torch.device(args.device)
        if args.task == "attributes":
            vocabulary = {
                name: sorted(
                    {
                        row[name]
                        for row in training
                        if row.get(name) and row[name] != "unknown"
                    }
                )
                for name in args.heads
            }
            if any(len(values) < 2 for values in vocabulary.values()):
                raise ValueError(
                    "Setiap head perlu minimal dua kelas berlabel pada split train."
                )
            if any(
                not any(row.get(name) in vocabulary[name] for row in validation)
                for name in vocabulary
            ):
                raise ValueError(
                    "Setiap head memerlukan label validation yang dikenal."
                )
            model = AttributeCNN(vocabulary, pretrained=not args.from_scratch).to(
                device
            )
            dataset = AttributeImages(args.data, training, vocabulary, training=True)
            loader = DataLoader(
                dataset,
                batch_size=args.batch_size,
                shuffle=True,
                generator=torch.Generator().manual_seed(args.seed),
            )
        else:
            if not any(row.get("plate_bbox") for row in training) or not any(
                row.get("plate_bbox") for row in validation
            ):
                raise ValueError(
                    "Detektor pelat memerlukan plate_bbox pada train dan validation."
                )
            vocabulary = {"plate": ["background", "plate"]}
            model = build_plate_detector(pretrained=not args.from_scratch).to(device)
            loader = DataLoader(
                PlateImages(args.data, training),
                batch_size=args.batch_size,
                shuffle=True,
                collate_fn=collate_detection,
                generator=torch.Generator().manual_seed(args.seed),
            )
        optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate)
        args.output.mkdir(parents=True)
        config = {
            key: str(value) if isinstance(value, Path) else value
            for key, value in vars(args).items()
            if key != "handler"
        }
        fingerprint = hashlib.sha256(args.manifest.read_bytes()).hexdigest()
        self.model = model
        self.optimizer = optimizer
        self.device = device
        self.loader = loader
        self.vocabulary = vocabulary
        self.validation = validation
        self.fingerprint = fingerprint
        self.config = config
        self.history = []

    def fit(self):
        args = self.args
        model = self.model
        optimizer = self.optimizer
        device = self.device
        loader = self.loader
        vocabulary = self.vocabulary
        validation = self.validation
        fingerprint = self.fingerprint
        config = self.config
        history, best = self.history, float("-inf")
        for epoch in range(1, args.epochs + 1):
            started = time.perf_counter()
            model.train()
            # Frozen batch statistics also support a final batch containing one image.
            for module in model.modules():
                if isinstance(module, nn.BatchNorm2d):
                    module.eval()
            losses = []
            for images, labels in loader:
                optimizer.zero_grad(set_to_none=True)
                if args.task == "attributes":
                    logits = model(images.to(device))
                    targets = {name: value.to(device) for name, value in labels.items()}
                    parts = [
                        nn.functional.cross_entropy(
                            values[targets[name] >= 0],
                            targets[name][targets[name] >= 0],
                        )
                        for name, values in logits.items()
                        if (targets[name] >= 0).any()
                    ]
                    if not parts:
                        continue
                    loss = torch.stack(parts).mean()
                else:
                    loss = sum(
                        model(
                            [image.to(device) for image in images],
                            [
                                {key: value.to(device) for key, value in target.items()}
                                for target in labels
                            ],
                        ).values()
                    )
                loss.backward()
                optimizer.step()
                losses.append(loss.detach().item())
            if not losses:
                raise ValueError("Tidak ada batch yang memiliki label pelatihan.")
            report = evaluate_model(
                model, args.task, args.data, validation, vocabulary, device
            )
            score = (
                statistics.mean(value["macro_f1"] for value in report.values())
                if args.task == "attributes"
                else report["map50_95"]
            )
            entry = {
                "epoch": epoch,
                "loss": statistics.mean(losses),
                "validation": report,
                "seconds": round(time.perf_counter() - started, 2),
            }
            history.append(entry)
            if score > best:
                best = score
                atomic_checkpoint(
                    {
                        "version": 1,
                        "kind": "attributes"
                        if args.task == "attributes"
                        else "plate_detector",
                        "vocabulary": vocabulary,
                        "model_state": model.state_dict(),
                        "epoch": epoch,
                        "manifest_sha256": fingerprint,
                        "config": config,
                        "validation": report,
                    },
                    args.output / "best.pt",
                )
            (args.output / "history.json").write_text(
                json.dumps(history, indent=2), encoding="utf-8"
            )
            print(
                json.dumps(
                    {
                        "epoch": epoch,
                        "loss": entry["loss"],
                        "validation_score": score,
                        "seconds": entry["seconds"],
                    }
                ),
                flush=True,
            )
        print(f"Checkpoint terbaik: {args.output / 'best.pt'}", flush=True)
        return args.output / "best.pt"


def train(args):
    return AnnotatedVehicleTrainer(args).fit()


def collate_detection(batch):
    images, targets = zip(*batch)
    return list(images), list(targets)


@torch.inference_mode()
def evaluate_model(model, task, root, rows, vocabulary, device):
    model.eval()
    if task == "attributes":
        loader = DataLoader(AttributeImages(root, rows, vocabulary), batch_size=16)
        actual = {name: [] for name in vocabulary}
        predicted = {name: [] for name in vocabulary}
        for images, labels in loader:
            outputs = model(images.to(device))
            for name, values in outputs.items():
                actual[name].extend(
                    vocabulary[name][value] if value >= 0 else "unknown"
                    for value in labels[name].tolist()
                )
                predicted[name].extend(
                    vocabulary[name][value] for value in values.argmax(-1).tolist()
                )
        return {
            name: classification_metrics(actual[name], predicted[name], values)
            for name, values in vocabulary.items()
        }
    records = []
    for image, target in PlateImages(root, rows):
        result = model([image.to(device)])[0]
        records.append(
            {
                "truth": [
                    {"label": "plate", "box": box} for box in target["boxes"].tolist()
                ],
                "predictions": [
                    {"label": "plate", "box": box, "score": score}
                    for box, score in zip(
                        result["boxes"].tolist(), result["scores"].tolist()
                    )
                ],
            }
        )
    return detection_metrics(records)


def evaluate(args):
    rows = load_manifest(args.manifest, args.data)
    selected = [row for row in rows if row["split"] == args.split]
    if not selected:
        raise ValueError("Split evaluasi kosong.")
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    if (
        args.split in ("test", "validation")
        and checkpoint["manifest_sha256"]
        != hashlib.sha256(args.manifest.read_bytes()).hexdigest()
    ):
        raise ValueError("Manifest berbeda dari eksperimen pelatihan.")
    if args.split == "external":
        if args.training_manifest is None:
            raise ValueError(
                "Evaluasi eksternal memerlukan --training-manifest untuk memeriksa kebocoran hash dan grup."
            )
        reference = [
            json.loads(line)
            for line in args.training_manifest.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if (
            checkpoint["manifest_sha256"]
            != hashlib.sha256(args.training_manifest.read_bytes()).hexdigest()
        ):
            raise ValueError("Training manifest tidak sesuai dengan checkpoint.")
        if {row["sha256"] for row in reference} & {
            row["sha256"] for row in selected
        } or {row["group"] for row in reference} & {row["group"] for row in selected}:
            raise ValueError("Set eksternal bertumpang tindih dengan data pelatihan.")
    task = "attributes" if checkpoint["kind"] == "attributes" else "plate"
    model = (
        AttributeCNN(checkpoint["vocabulary"])
        if task == "attributes"
        else build_plate_detector()
    )
    model.load_state_dict(checkpoint["model_state"])
    torch.set_num_threads(4)
    report = evaluate_model(
        model, task, args.data, selected, checkpoint["vocabulary"], torch.device("cpu")
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps({"split": args.split, "metrics": report}, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, indent=2))


def prepare(args):
    if args.output.exists():
        raise ValueError(
            "Manifest sudah ada. Pilih path baru agar pembagian data tidak tertimpa."
        )
    rows = read_annotations(args.annotations, args.data)
    if args.external:
        for row in rows:
            row["split"] = "external"
    else:
        rows = split_annotations(rows, args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                split: sum(row["split"] == split for row in rows)
                for split in sorted({row["split"] for row in rows})
            }
        )
    )


def main():
    parser = argparse.ArgumentParser(
        description="Pelatihan dan evaluasi TNKB serta atribut kendaraan."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("prepare")
    command.add_argument("--annotations", type=Path, required=True)
    command.add_argument("--data", type=Path, required=True)
    command.add_argument("--output", type=Path, required=True)
    command.add_argument("--seed", type=int, default=42)
    command.add_argument("--external", action="store_true")
    command.set_defaults(handler=prepare)
    command = commands.add_parser("train")
    command.add_argument("--task", choices=("attributes", "plate"), required=True)
    command.add_argument("--data", type=Path, required=True)
    command.add_argument("--manifest", type=Path, required=True)
    command.add_argument("--output", type=Path, required=True)
    command.add_argument("--heads", nargs="+", choices=HEADS, default=list(HEADS))
    command.add_argument("--epochs", type=int, default=10)
    command.add_argument("--batch-size", type=int, default=8)
    command.add_argument("--learning-rate", type=float, default=0.0003)
    command.add_argument(
        "--device", default="cuda" if torch.cuda.is_available() else "cpu"
    )
    command.add_argument("--threads", type=int, default=4)
    command.add_argument("--seed", type=int, default=42)
    command.add_argument("--from-scratch", action="store_true")
    command.set_defaults(handler=train)
    command = commands.add_parser("evaluate")
    command.add_argument("--data", type=Path, required=True)
    command.add_argument("--manifest", type=Path, required=True)
    command.add_argument("--checkpoint", type=Path, required=True)
    command.add_argument("--training-manifest", type=Path)
    command.add_argument(
        "--split", choices=("test", "validation", "external"), default="test"
    )
    command.add_argument("--output", type=Path, required=True)
    command.set_defaults(handler=evaluate)
    command = commands.add_parser("ocr-metrics")
    command.add_argument("--predictions", type=Path, required=True)
    command.add_argument("--output", type=Path, required=True)

    def calculate(args):
        content = args.predictions.read_text(encoding="utf-8")
        try:
            payload = json.loads(content)
            rows = payload["predictions"] if isinstance(payload, dict) else payload
        except json.JSONDecodeError:
            rows = [json.loads(line) for line in content.splitlines() if line.strip()]
        report = OCRBenchmark().evaluate(rows)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))

    command.set_defaults(handler=calculate)
    args = parser.parse_args()
    try:
        args.handler(args)
    except (ValueError, FileNotFoundError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()

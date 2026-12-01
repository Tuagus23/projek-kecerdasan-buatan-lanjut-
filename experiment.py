import argparse
import csv
import math
import os
import statistics
import tempfile
import time
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Dataset

from vehicle_data import CLASSES, prepare_manifest
from vehicle_model import (
    ARCHITECTURES,
    inference_transform,
    load_rgb,
    training_transform,
)


ARTIFACTS = Path("artifacts")
CLASS_INDEX = {label: index for index, label in enumerate(CLASSES)}


class VehicleImages(Dataset):
    def __init__(self, root, rows, transform):
        self.root = root
        self.rows = rows
        self.transform = transform

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        image = self.transform(load_rgb(self.root / row["path"]))
        return image, CLASS_INDEX[row["label"]], row["path"]


def dataset_loader(root, rows, architecture, batch_size, *, seed=None):
    training = seed is not None
    transform = (
        training_transform(architecture)
        if training
        else inference_transform(architecture)
    )
    generator = torch.Generator().manual_seed(seed) if training else None
    return DataLoader(
        VehicleImages(root, rows, transform),
        batch_size=batch_size,
        shuffle=training,
        generator=generator,
    )


def metrics(matrix):
    per_class = {}
    for index, name in enumerate(CLASSES):
        correct = matrix[index][index]
        support = sum(matrix[index])
        predicted = sum(row[index] for row in matrix)
        per_class[name] = {
            "support": support,
            "precision": correct / predicted if predicted else 0.0,
            "recall": correct / support if support else 0.0,
            "f1": 2 * correct / (support + predicted) if support + predicted else 0.0,
        }
    total = sum(map(sum, matrix))
    return {
        "accuracy": sum(matrix[index][index] for index in range(len(CLASSES))) / total,
        "macro_f1": statistics.mean(item["f1"] for item in per_class.values()),
        "per_class": per_class,
        "confusion_matrix": matrix,
        "class_order": list(CLASSES),
        "total": total,
    }


@torch.inference_mode()
def evaluate(model, loader, device, *, keep_errors=False):
    model.eval()
    matrix = torch.zeros(len(CLASSES) ** 2, dtype=torch.int64)
    errors = []
    for images, labels, paths in loader:
        logits = model(images.to(device)).cpu()
        predicted = logits.argmax(dim=1)
        matrix += torch.bincount(
            labels * len(CLASSES) + predicted, minlength=matrix.numel()
        )
        if keep_errors:
            scores = logits.softmax(dim=1).amax(dim=1).tolist()
            for path, actual, prediction, score in zip(
                paths, labels.tolist(), predicted.tolist(), scores
            ):
                if actual != prediction:
                    errors.append(
                        {
                            "path": path,
                            "actual": CLASSES[actual],
                            "prediction": CLASSES[prediction],
                            "score": score,
                        }
                    )
    return metrics(matrix.reshape(len(CLASSES), len(CLASSES)).tolist()), errors


def run_train_epoch(model, loader, criterion, optimizer, device):
    model.train()
    total_loss = 0.0
    total_batches = len(loader)
    progress_interval = max(1, math.ceil(total_batches / 4))
    for step, (images, labels, _) in enumerate(loader, 1):
        images, labels = images.to(device), labels.to(device)
        optimizer.zero_grad(set_to_none=True)
        loss = criterion(model(images), labels)
        loss.backward()
        optimizer.step()
        total_loss += loss.detach().item() * len(labels)
        if total_batches >= 20 and step % progress_interval == 0:
            print(f"  Batch train {step}/{total_batches}", flush=True)
    return total_loss / len(loader.dataset)


def atomic_checkpoint(payload, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        checkpoint = Path(temporary) / "checkpoint.pt"
        torch.save(payload, checkpoint)
        checkpoint.replace(destination)


def train(args):
    from research.classification import (
        ClassificationDataModule,
        ClassificationTrainer,
        TrainingConfig,
    )

    config = TrainingConfig(
        architecture=args.model,
        output=args.output,
        epochs=args.epochs,
        patience=args.patience,
        batch_size=args.batch_size,
        seed=args.seed,
        device=args.device,
        learning_rate=args.lr,
        class_weighted=args.class_weighted,
        from_scratch=args.from_scratch,
        tensorboard=getattr(args, "tensorboard", False),
    )
    trainer = ClassificationTrainer(
        ClassificationDataModule(args.data, args.manifest), config
    )
    print(
        f"Checkpoint disimpan di {trainer.fit()} (epoch {trainer.best_epoch}).",
        flush=True,
    )


@torch.inference_mode()
def cpu_latency(model, image, repeats=30):
    batch = image.unsqueeze(0)
    for _ in range(5):
        model(batch)
    samples_ms = []
    for _ in range(repeats):
        start = time.perf_counter()
        model(batch)
        samples_ms.append((time.perf_counter() - start) * 1000)
    return {
        "median_ms": statistics.median(samples_ms),
        "p95_ms": statistics.quantiles(samples_ms, n=100, method="inclusive")[94],
        "warmup": 5,
        "repeats": repeats,
        "torch_threads": torch.get_num_threads(),
    }


def write_errors(output_path, errors):
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["path", "actual", "prediction", "score"]
        )
        writer.writeheader()
        writer.writerows(errors)


def compare(args):
    from research.classification import ClassificationDataModule, EvaluationExperiment

    experiment = EvaluationExperiment(
        ClassificationDataModule(args.data, args.manifest),
        args.checkpoints,
        args.output,
        batch_size=args.batch_size,
    )
    return experiment.run(external_data=args.external_data)


def prepare(args):
    rows = prepare_manifest(
        args.data,
        args.manifest,
        args.seed,
        args.groups,
        exclude_generated=args.exclude_generated,
    )
    for split in ("train", "val", "test"):
        counts = {
            name: sum(row["split"] == split and row["label"] == name for row in rows)
            for name in CLASSES
        }
        print(
            f"{split}: "
            + ", ".join(f"{name} {count}" for name, count in counts.items())
        )
    print(f"Manifest disimpan di {args.manifest}.")


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Nilai harus lebih besar dari nol.")
    return number


def main():
    parser = argparse.ArgumentParser(
        description="Eksperimen klasifikasi bus, mobil, dan motor."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    preparation = commands.add_parser(
        "prepare", help="Buat dan kunci split dari dataset sumber."
    )
    training = commands.add_parser(
        "train", help="Latih model dan pilih checkpoint pada validation set."
    )
    comparison = commands.add_parser(
        "compare", help="Bandingkan kedua checkpoint pada test set yang sama."
    )
    for command in (preparation, training, comparison):
        command.add_argument("--data", type=Path, required=True)
        command.add_argument(
            "--manifest", type=Path, default=ARTIFACTS / "manifest.csv"
        )
    for command in (preparation, training):
        command.add_argument("--seed", type=int, default=42)
    for command in (training, comparison):
        command.add_argument("--batch-size", type=positive_int, default=32)
        command.add_argument(
            "--cpu-threads", type=positive_int, default=min(4, os.cpu_count() or 1)
        )
    preparation.add_argument("--groups", type=Path)
    preparation.add_argument(
        "--exclude-generated",
        action="store_true",
        help="Lewati file aug_<nomor>_* dari notebook lama.",
    )
    preparation.set_defaults(run=prepare)
    training.add_argument("--model", choices=ARCHITECTURES, required=True)
    training.add_argument("--epochs", type=positive_int, default=20)
    training.add_argument("--patience", type=positive_int, default=5)
    training.add_argument("--lr", type=float)
    training.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    training.add_argument("--class-weighted", action="store_true")
    training.add_argument(
        "--from-scratch",
        action="store_true",
        help="Untuk MobileNet tanpa bobot ImageNet.",
    )
    training.add_argument("--output", type=Path, default=ARTIFACTS)
    training.add_argument(
        "--tensorboard",
        action="store_true",
        help="Tulis event loss, metrik dan histogram bobot.",
    )
    training.set_defaults(run=train)
    comparison.add_argument("--checkpoints", type=Path, default=ARTIFACTS)
    comparison.add_argument("--output", type=Path, default=ARTIFACTS / "evaluation")
    comparison.add_argument("--external-data", type=Path)
    comparison.set_defaults(run=compare)
    args = parser.parse_args()

    if args.command == "train" and args.lr is not None:
        if not math.isfinite(args.lr) or args.lr <= 0:
            parser.error("--lr harus berupa angka positif dan terbatas.")
    if args.command != "prepare":
        torch.set_num_threads(args.cpu_threads)
    try:
        args.run(args)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Gagal: {error}\n")


if __name__ == "__main__":
    main()

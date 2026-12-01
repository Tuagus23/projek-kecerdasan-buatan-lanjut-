"""Objects shared by the classification CLI and the Colab workflow."""

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import random

import numpy as np
import torch
from torch import nn

from vehicle_data import CLASSES, read_manifest
from vehicle_model import CHECKPOINT_VERSION, MOBILENET_WEIGHTS, build_model


def tensorboard_directory(path):
    resolved = str(Path(path).resolve())
    # TensorBoard uses byte paths on Windows, which need the extended prefix past MAX_PATH.
    return (
        "\\\\?\\" + resolved
        if os.name == "nt" and not resolved.startswith("\\\\?\\")
        else resolved
    )


@dataclass(frozen=True)
class TrainingConfig:
    architecture: str
    output: Path
    epochs: int = 20
    patience: int = 5
    batch_size: int = 32
    seed: int = 42
    device: str = "auto"
    learning_rate: float | None = None
    class_weighted: bool = False
    from_scratch: bool = False
    tensorboard: bool = False

    def __post_init__(self):
        if min(self.epochs, self.patience, self.batch_size) < 1:
            raise ValueError("Epoch, patience dan batch size harus positif.")
        if self.learning_rate is not None and (
            not np.isfinite(self.learning_rate) or self.learning_rate <= 0
        ):
            raise ValueError("Learning rate harus positif dan terbatas.")


class ClassificationDataModule:
    def __init__(self, root, manifest):
        self.root, self.manifest = Path(root), Path(manifest)
        self.rows = read_manifest(self.root, self.manifest)
        self.fingerprint = hashlib.sha256(self.manifest.read_bytes()).hexdigest()

    def split(self, name):
        rows = [row for row in self.rows if row["split"] == name]
        if not rows:
            raise ValueError(f"Split {name} kosong.")
        return rows

    def loader(self, split, architecture, batch_size=32, *, seed=None):
        from experiment import dataset_loader

        if seed is not None and split != "train":
            raise ValueError("Augmentasi dan shuffle hanya untuk train.")
        return dataset_loader(
            self.root, self.split(split), architecture, batch_size, seed=seed
        )

    def audit(self):
        return {
            "manifest_sha256": self.fingerprint,
            "counts": {
                split: {
                    name: sum(r["label"] == name for r in self.split(split))
                    for name in CLASSES
                }
                for split in ("train", "val", "test")
            },
            "group_metadata_complete": all(row.get("group") for row in self.rows),
            "limitation": "Hash mendeteksi duplikat identik; kemiripan visual dan independensi sumber belum dipastikan.",
        }


class ClassificationTrainer:
    def __init__(self, data: ClassificationDataModule, config: TrainingConfig):
        self.data, self.config = data, config
        selected = (
            ("cuda" if torch.cuda.is_available() else "cpu")
            if config.device == "auto"
            else config.device
        )
        self.device = torch.device(selected)
        if self.device.type == "cuda" and not torch.cuda.is_available():
            raise ValueError("CUDA tidak tersedia.")
        self.pretrained = (
            config.architecture == "mobilenet_v3_small" and not config.from_scratch
        )
        self.learning_rate = config.learning_rate or (
            0.0003 if self.pretrained else 0.001
        )
        self.history = []
        self.best_epoch = 0

    def fit(self):
        from experiment import atomic_checkpoint, evaluate, run_train_epoch

        config = self.config
        self.history.clear()
        self.best_epoch = 0
        random.seed(config.seed)
        np.random.seed(config.seed)
        torch.manual_seed(config.seed)
        torch.use_deterministic_algorithms(True, warn_only=True)
        self.model = build_model(config.architecture, pretrained=self.pretrained).to(
            self.device
        )
        self.optimizer = torch.optim.Adam(
            self.model.parameters(), lr=self.learning_rate
        )
        weights = None
        if config.class_weighted:
            rows = self.data.split("train")
            counts = [sum(row["label"] == name for row in rows) for name in CLASSES]
            weights = torch.tensor(
                [len(rows) / (len(CLASSES) * count) for count in counts],
                device=self.device,
            )
        self.criterion = nn.CrossEntropyLoss(weight=weights, label_smoothing=0.1)
        train_loader = self.data.loader(
            "train", config.architecture, config.batch_size, seed=config.seed
        )
        val_loader = self.data.loader("val", config.architecture, config.batch_size)
        output = Path(config.output)
        output.mkdir(parents=True, exist_ok=True)
        self.checkpoint = output / f"{config.architecture}.pt"
        writer = None
        if config.tensorboard:
            from torch.utils.tensorboard import SummaryWriter

            writer = SummaryWriter(
                tensorboard_directory(output / "tensorboard" / config.architecture)
            )
        best_score = -1.0
        try:
            for epoch in range(1, config.epochs + 1):
                loss = run_train_epoch(
                    self.model,
                    train_loader,
                    self.criterion,
                    self.optimizer,
                    self.device,
                )
                validation, _ = evaluate(self.model, val_loader, self.device)
                entry = {
                    "epoch": epoch,
                    "train_loss": loss,
                    "val_macro_f1": validation["macro_f1"],
                    "val_accuracy": validation["accuracy"],
                }
                self.history.append(entry)
                (output / f"{config.architecture}_history.json").write_text(
                    json.dumps(self.history, indent=2), encoding="utf-8"
                )
                if writer:
                    for key, value in entry.items():
                        if key != "epoch":
                            writer.add_scalar(key, value, epoch)
                    writer.add_scalar("learning_rate", self.learning_rate, epoch)
                    writer.add_histogram(
                        "classifier_weights",
                        list(self.model.parameters())[-2].detach(),
                        epoch,
                    )
                    writer.flush()
                print(
                    f"{config.architecture} epoch {epoch}/{config.epochs}: loss={loss:.4f}, val macro-F1={validation['macro_f1']:.4f}",
                    flush=True,
                )
                if validation["macro_f1"] > best_score:
                    best_score, self.best_epoch = validation["macro_f1"], epoch
                    atomic_checkpoint(
                        {
                            "version": CHECKPOINT_VERSION,
                            "architecture": config.architecture,
                            "classes": list(CLASSES),
                            "model_state": self.model.state_dict(),
                            "manifest_sha256": self.data.fingerprint,
                            "best_epoch": epoch,
                            "validation": validation,
                            "pretrained_weights": MOBILENET_WEIGHTS.name
                            if self.pretrained
                            else None,
                            "training": {
                                "seed": config.seed,
                                "learning_rate": self.learning_rate,
                                "batch_size": config.batch_size,
                                "class_weighted": config.class_weighted,
                            },
                        },
                        self.checkpoint,
                    )
                if epoch - self.best_epoch >= config.patience:
                    break
        finally:
            if writer:
                writer.close()
        return self.checkpoint


@dataclass
class PredictionSet:
    paths: list[str]
    labels: np.ndarray
    logits: np.ndarray

    def __post_init__(self):
        self.labels = np.asarray(self.labels, dtype=int)
        self.logits = np.asarray(self.logits, dtype=float)
        if self.logits.shape != (
            len(self.paths),
            len(CLASSES),
        ) or self.labels.shape != (len(self.paths),):
            raise ValueError("Dimensi prediksi tidak cocok.")
        if (
            not len(self.paths)
            or len(set(self.paths)) != len(self.paths)
            or not np.isfinite(self.logits).all()
        ):
            raise ValueError(
                "Prediksi kosong, path berulang atau logits tidak terbatas."
            )
        if ((self.labels < 0) | (self.labels >= len(CLASSES))).any():
            raise ValueError("Label di luar urutan kelas.")

    def probabilities(self, temperature=1.0):
        if not np.isfinite(temperature) or temperature <= 0:
            raise ValueError("Temperature harus positif dan terbatas.")
        shifted = self.logits / temperature
        shifted -= shifted.max(axis=1, keepdims=True)
        exp = np.exp(shifted)
        return exp / exp.sum(axis=1, keepdims=True)

    def save(self, destination):
        import pandas as pd

        probability = self.probabilities()
        predicted = probability.argmax(1)
        frame = pd.DataFrame(
            {
                "path": self.paths,
                "actual": [CLASSES[i] for i in self.labels],
                "prediction": [CLASSES[i] for i in predicted],
                "score": probability.max(1),
                "correct": predicted == self.labels,
            }
        )
        for index, name in enumerate(CLASSES):
            frame[f"probability_{name}"] = probability[:, index]
            frame[f"logit_{name}"] = self.logits[:, index]
        frame.to_csv(destination, index=False)
        return frame


class ClassificationEvaluator:
    @torch.inference_mode()
    def predict(self, model, loader, device="cpu"):
        model = model.to(device).eval()
        paths, labels, logits = [], [], []
        for images, target, batch_paths in loader:
            logits.append(model(images.to(device)).cpu().numpy())
            paths.extend(batch_paths)
            labels.extend(target.tolist())
        if not logits:
            raise ValueError("Dataset evaluasi kosong.")
        return PredictionSet(paths, np.array(labels), np.concatenate(logits))

    def report(self, predictions: PredictionSet, *, temperature=1.0, bins=10):
        from sklearn.metrics import (
            average_precision_score,
            precision_recall_curve,
            roc_auc_score,
            roc_curve,
        )
        from experiment import metrics

        probabilities = predictions.probabilities(temperature)
        labels, predicted = predictions.labels, probabilities.argmax(1)
        matrix = np.bincount(
            labels * len(CLASSES) + predicted, minlength=len(CLASSES) ** 2
        ).reshape(len(CLASSES), -1)
        report = metrics(matrix.tolist())
        support = matrix.sum(1)
        report["balanced_accuracy"] = float(
            np.mean(
                [matrix[i, i] / support[i] for i in range(len(CLASSES)) if support[i]]
            )
        )
        report["weighted_f1"] = float(
            sum(
                report["per_class"][name]["f1"] * support[i]
                for i, name in enumerate(CLASSES)
            )
            / len(labels)
        )
        correct = predicted == labels
        confidence = probabilities.max(1)
        if bins < 1:
            raise ValueError("Jumlah bin harus positif.")
        bin_index = np.minimum((confidence * bins).astype(int), bins - 1)
        reliability = []
        for index in range(bins):
            mask = bin_index == index
            reliability.append(
                {
                    "lower": index / bins,
                    "upper": (index + 1) / bins,
                    "count": int(mask.sum()),
                    "confidence": float(confidence[mask].mean())
                    if mask.any()
                    else None,
                    "accuracy": float(correct[mask].mean()) if mask.any() else None,
                }
            )
        report["calibration"] = {
            "temperature": float(temperature),
            "bins": reliability,
            "ece": float(
                sum(
                    item["count"]
                    / len(labels)
                    * abs(item["accuracy"] - item["confidence"])
                    for item in reliability
                    if item["count"]
                )
            ),
            "nll": float(
                -np.log(
                    np.clip(probabilities[np.arange(len(labels)), labels], 1e-15, 1)
                ).mean()
            ),
            "brier_multiclass": float(
                ((probabilities - np.eye(len(CLASSES))[labels]) ** 2).sum(1).mean()
            ),
            "brier_definition": "Mean per-image sum of squared class errors; range 0..2.",
        }
        report["curves"] = {}
        for index, name in enumerate(CLASSES):
            binary = labels == index
            if binary.all() or not binary.any():
                report["curves"][name] = {
                    "available": False,
                    "reason": "Memerlukan contoh positif dan negatif.",
                }
                continue
            fpr, tpr, _ = roc_curve(binary, probabilities[:, index])
            precision, recall, _ = precision_recall_curve(
                binary, probabilities[:, index]
            )
            report["curves"][name] = {
                "available": True,
                "roc_auc": float(roc_auc_score(binary, probabilities[:, index])),
                "average_precision": float(
                    average_precision_score(binary, probabilities[:, index])
                ),
                "prevalence": float(binary.mean()),
                "fpr": fpr.tolist(),
                "tpr": tpr.tolist(),
                "precision": precision.tolist(),
                "recall": recall.tolist(),
            }
        n, p, z = len(labels), float(correct.mean()), 1.959963984540054
        denominator = 1 + z * z / n
        center = (p + z * z / (2 * n)) / denominator
        half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
        report["accuracy_ci95"] = {
            "lower": float(center - half),
            "upper": float(center + half),
            "method": "Wilson; assumes independent images",
        }
        return report

    def fit_temperature(self, validation: PredictionSet):
        from scipy.optimize import minimize_scalar

        def nll(log_temperature):
            p = validation.probabilities(np.exp(log_temperature))
            return float(
                -np.log(
                    np.clip(p[np.arange(len(p)), validation.labels], 1e-15, 1)
                ).mean()
            )

        result = minimize_scalar(nll, bounds=(-3, 3), method="bounded")
        return (
            float(np.exp(result.x)) if result.success and result.fun <= nll(0) else 1.0
        )

    def paired_bootstrap(
        self, first: PredictionSet, second: PredictionSet, *, repeats=1000, seed=42
    ):
        from sklearn.metrics import f1_score

        if first.paths != second.paths or not np.array_equal(
            first.labels, second.labels
        ):
            raise ValueError(
                "Bootstrap berpasangan memerlukan urutan path dan label yang sama."
            )
        if repeats < 2:
            raise ValueError("Minimal dua replikasi bootstrap.")
        rng = np.random.default_rng(seed)
        groups = [
            np.flatnonzero(first.labels == index) for index in np.unique(first.labels)
        ]
        a, b = first.logits.argmax(1), second.logits.argmax(1)
        samples = []
        for _ in range(repeats):
            indices = np.concatenate(
                [rng.choice(group, len(group), replace=True) for group in groups]
            )
            scores = [
                f1_score(
                    first.labels[indices],
                    pred[indices],
                    labels=list(range(len(CLASSES))),
                    average="macro",
                    zero_division=0,
                )
                for pred in (a, b)
            ]
            samples.append([*scores, scores[1] - scores[0]])
        interval = np.quantile(samples, [0.025, 0.975], axis=0).T
        return {
            "first_macro_f1_ci95": interval[0].tolist(),
            "second_macro_f1_ci95": interval[1].tolist(),
            "delta_second_minus_first_ci95": interval[2].tolist(),
            "repeats": repeats,
            "seed": seed,
            "method": "Paired stratified image bootstrap; conditional on fixed class counts and trained checkpoints.",
            "limitation": "Does not estimate training-seed variance or source/session correlation.",
        }


class EvaluationExperiment:
    def __init__(
        self,
        data: ClassificationDataModule,
        checkpoints,
        output,
        *,
        batch_size=32,
        seed=42,
    ):
        self.data, self.checkpoints, self.output = data, Path(checkpoints), Path(output)
        self.batch_size, self.seed = batch_size, seed
        self.evaluator = ClassificationEvaluator()
        self.predictions, self.frames, self.models = {}, {}, {}

    def run(self, *, external_data=None, bootstrap_repeats=1000):
        from experiment import cpu_latency, dataset_loader, write_errors
        from vehicle_data import read_external_data
        from vehicle_model import ARCHITECTURES, load_checkpoint

        self.output.mkdir(parents=True, exist_ok=True)
        external = None
        if external_data is not None:
            external_data = Path(external_data)
            external = read_external_data(external_data)
            if {r["sha256"] for r in external} & {r["sha256"] for r in self.data.rows}:
                raise ValueError(
                    "Uji eksternal memuat gambar identik dengan dataset utama."
                )
        report = {
            "manifest_sha256": self.data.fingerprint,
            "data_audit": self.data.audit(),
            "models": {},
        }
        for architecture in ARCHITECTURES:
            path = self.checkpoints / f"{architecture}.pt"
            model, metadata = load_checkpoint(path)
            if (
                metadata.get("architecture") != architecture
                or metadata.get("manifest_sha256") != self.data.fingerprint
            ):
                raise ValueError(
                    f"Checkpoint {path} tidak cocok dengan arsitektur atau manifest."
                )
            self.models[architecture] = model
            validation = self.evaluator.predict(
                model, self.data.loader("val", architecture, self.batch_size)
            )
            temperature = self.evaluator.fit_temperature(validation)
            validation.save(self.output / f"{architecture}_validation_predictions.csv")
            loader = self.data.loader("test", architecture, self.batch_size)
            predictions = self.evaluator.predict(model, loader)
            self.predictions[architecture] = predictions
            frame = predictions.save(
                self.output / f"{architecture}_test_predictions.csv"
            )
            self.frames[architecture] = frame
            errors = frame.loc[
                ~frame["correct"], ["path", "actual", "prediction", "score"]
            ].to_dict("records")
            write_errors(self.output / f"{architecture}_test_errors.csv", errors)
            result = {
                "checkpoint": str(path),
                "checkpoint_bytes": path.stat().st_size,
                "parameters": sum(p.numel() for p in model.parameters()),
                **{
                    key: metadata[key]
                    for key in (
                        "validation",
                        "best_epoch",
                        "pretrained_weights",
                        "training",
                    )
                },
                "test": self.evaluator.report(predictions),
                "test_calibrated": self.evaluator.report(
                    predictions, temperature=temperature
                ),
                "temperature_fit": {
                    "split": "val",
                    "samples": len(validation.paths),
                    "value": temperature,
                    "path_overlap_with_test": bool(
                        set(validation.paths) & set(predictions.paths)
                    ),
                },
                "cpu_forward": cpu_latency(model, loader.dataset[0][0]),
            }
            if result["temperature_fit"]["path_overlap_with_test"]:
                raise ValueError("Validation dan test bertumpang tindih.")
            if external is not None:
                external_predictions = self.evaluator.predict(
                    model,
                    dataset_loader(
                        external_data, external, architecture, self.batch_size
                    ),
                )
                result["external"] = self.evaluator.report(external_predictions)
                result["external_calibrated"] = self.evaluator.report(
                    external_predictions, temperature=temperature
                )
                external_frame = external_predictions.save(
                    self.output / f"{architecture}_external_predictions.csv"
                )
                write_errors(
                    self.output / f"{architecture}_external_errors.csv",
                    external_frame.loc[
                        ~external_frame["correct"],
                        ["path", "actual", "prediction", "score"],
                    ].to_dict("records"),
                )
            report["models"][architecture] = result
            print(
                f"{architecture}: test accuracy {result['test']['accuracy']:.4f}; macro-F1 {result['test']['macro_f1']:.4f}",
                flush=True,
            )
        report["paired_comparison"] = self.evaluator.paired_bootstrap(
            self.predictions[ARCHITECTURES[0]],
            self.predictions[ARCHITECTURES[1]],
            repeats=bootstrap_repeats,
            seed=self.seed,
        )
        report["protocol"] = {
            "checkpoint_selection": "validation macro-F1",
            "temperature_fit": "validation NLL only",
            "test_role": "Final evaluation and exploratory diagnostics; no threshold or hyperparameter selection.",
            "latency": "CPU forward only, preprocessed image, batch 1; excludes I/O, OCR and tracking.",
            "probability_curves": "One-vs-rest; unavailable without positives and negatives.",
            "generalization": "Source/session metadata incomplete: do not interpret image CI as field-performance CI.",
        }
        (self.output / "comparison.json").write_text(
            json.dumps(report, indent=2, allow_nan=False), encoding="utf-8"
        )
        self.report = report
        return report


class ModelInspector:
    def __init__(self, output):
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=True)

    @torch.inference_mode()
    def export(self, model, architecture, history, *, archived=True):
        import onnx
        from torch.utils.tensorboard import SummaryWriter

        model = model.cpu().eval()
        sample = torch.zeros(1, 3, 224, 224)
        path = self.output / f"{architecture}.onnx"
        torch.onnx.export(
            model,
            sample,
            str(path),
            input_names=["normalized_image"],
            output_names=["logits"],
            opset_version=17,
            dynamo=False,
            dynamic_axes={"normalized_image": {0: "batch"}, "logits": {0: "batch"}},
        )
        onnx.checker.check_model(str(path))
        event_root = (
            self.output
            / "tensorboard"
            / ("archived_cpu" if archived else "fresh_training")
            / architecture
        )
        with SummaryWriter(tensorboard_directory(event_root)) as writer:
            writer.add_text(
                "provenance",
                "Historical CPU one-epoch logs; graph exported now."
                if archived
                else "Fresh training logs.",
            )
            for entry in history:
                for key in ("train_loss", "val_macro_f1", "val_accuracy"):
                    writer.add_scalar(key, entry[key], entry["epoch"])
            writer.add_graph(model, sample)
            writer.add_histogram(
                "classifier_weights", list(model.parameters())[-2], history[-1]["epoch"]
            )
        return path

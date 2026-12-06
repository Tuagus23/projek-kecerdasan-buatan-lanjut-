"""Metrik, kalibrasi, grafik, dan penjelasan model klasifikasi."""

import json
import math
import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from scipy.optimize import minimize_scalar
from scipy.special import softmax
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)

from .data import CLASSES, image_transform
from .models import VehicleClassifier


class ClassifierEvaluator:
    """Memuat satu checkpoint, memprediksi, dan menyimpan laporan tanpa training."""

    def __init__(self, checkpoint, output, fingerprint=None, device="cpu", seed=42):
        self.model, self.metadata = VehicleClassifier.load(
            checkpoint, device, fingerprint
        )
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=True)
        self.seed = seed
        self.temperature = 1.0

    @torch.inference_mode()
    def predict(self, loader):
        self.model.eval()
        device = next(self.model.parameters()).device
        paths, labels, logits = [], [], []
        for images, targets, names in loader:
            logits.append(self.model(images.to(device)).cpu().numpy())
            labels.extend(targets.tolist())
            paths.extend(names)
        if not labels:
            raise ValueError("Tidak ada gambar untuk dievaluasi.")
        return {
            "paths": paths,
            "labels": np.array(labels),
            "logits": np.concatenate(logits),
        }

    def calibrate(self, validation):
        def objective(log_temperature):
            probabilities = softmax(
                validation["logits"] / math.exp(log_temperature), axis=1
            )
            return log_loss(
                validation["labels"], probabilities, labels=range(len(CLASSES))
            )

        result = minimize_scalar(objective, bounds=(-3, 3), method="bounded")
        self.temperature = (
            math.exp(float(result.x)) if result.fun < objective(0) else 1.0
        )
        return self.temperature

    def report(self, predictions, temperature=1.0, bootstrap=1000):
        if not np.isfinite(temperature) or temperature <= 0:
            raise ValueError("Temperature harus positif dan terbatas.")
        labels, logits = predictions["labels"], predictions["logits"]
        if (
            len(labels) == 0
            or logits.shape != (len(labels), len(CLASSES))
            or not np.isfinite(logits).all()
        ):
            raise ValueError(
                "Label/logits harus terisi, terbatas, dan memiliki tiga kolom."
            )
        probabilities = softmax(logits / temperature, axis=1)
        predicted = probabilities.argmax(1)
        scores = probabilities.max(1)
        correct = predicted == labels
        accuracy = float(correct.mean())
        n, z = len(labels), 1.96
        center = (accuracy + z * z / (2 * n)) / (1 + z * z / n)
        radius = (
            z
            * math.sqrt(accuracy * (1 - accuracy) / n + z * z / (4 * n * n))
            / (1 + z * z / n)
        )
        bins, ece = [], 0.0
        for index in range(10):
            mask = (scores >= index / 10) & (
                (scores < (index + 1) / 10) if index < 9 else (scores <= 1)
            )
            confidence = float(scores[mask].mean()) if mask.any() else None
            bin_accuracy = float(correct[mask].mean()) if mask.any() else None
            if mask.any():
                ece += float(mask.mean()) * abs(confidence - bin_accuracy)
            bins.append(
                {
                    "lower": index / 10,
                    "count": int(mask.sum()),
                    "confidence": confidence,
                    "accuracy": bin_accuracy,
                }
            )
        curves = {}
        for index, label in enumerate(CLASSES):
            truth = labels == index
            if truth.all() or not truth.any():
                curves[label] = {"available": False}
                continue
            fpr, tpr, _ = roc_curve(truth, probabilities[:, index])
            precision, recall, _ = precision_recall_curve(
                truth, probabilities[:, index]
            )
            curves[label] = {
                "available": True,
                "roc_auc": float(roc_auc_score(truth, probabilities[:, index])),
                "average_precision": float(
                    average_precision_score(truth, probabilities[:, index])
                ),
                "fpr": fpr.tolist(),
                "tpr": tpr.tolist(),
                "precision": precision.tolist(),
                "recall": recall.tolist(),
            }
        report = {
            "samples": n,
            "accuracy": accuracy,
            "accuracy_ci95": [max(0, center - radius), min(1, center + radius)],
            "macro_f1": float(
                f1_score(
                    labels, predicted, labels=range(3), average="macro", zero_division=0
                )
            ),
            "per_class": classification_report(
                labels,
                predicted,
                labels=range(3),
                target_names=CLASSES,
                output_dict=True,
                zero_division=0,
            ),
            "confusion_matrix": confusion_matrix(
                labels, predicted, labels=range(3)
            ).tolist(),
            "curves": curves,
            "calibration": {
                "temperature": temperature,
                "ece": ece,
                "nll": float(log_loss(labels, probabilities, labels=range(3))),
                "brier": float(
                    ((probabilities - np.eye(3)[labels]) ** 2).sum(1).mean()
                ),
                "bins": bins,
            },
        }
        if bootstrap:
            rng = np.random.default_rng(self.seed)
            strata = [np.flatnonzero(labels == label) for label in np.unique(labels)]
            values = []
            for _ in range(bootstrap):
                selection = np.concatenate(
                    [rng.choice(group, len(group)) for group in strata]
                )
                values.append(
                    f1_score(
                        labels[selection],
                        predicted[selection],
                        labels=range(3),
                        average="macro",
                        zero_division=0,
                    )
                )
            report["macro_f1_ci95"] = np.quantile(values, [0.025, 0.975]).tolist()
        return report

    def evaluate(self, data, batch_size=32, bootstrap=1000):
        validation = self.predict(data.loader("val", batch_size))
        self.calibrate(validation)
        predictions = self.predict(data.loader("test", batch_size))
        report = self.report(predictions, bootstrap=bootstrap)
        report["calibrated"] = self.report(predictions, self.temperature, bootstrap=0)
        report["best_epoch"] = self.metadata["best_epoch"]
        self.save_predictions(predictions, "test")
        (self.output / "report.json").write_text(
            json.dumps(report, indent=2, allow_nan=False), encoding="utf-8"
        )
        self.predictions = predictions
        return report

    def save_predictions(self, predictions, name):
        probabilities = softmax(predictions["logits"], axis=1)
        calibrated = softmax(predictions["logits"] / self.temperature, axis=1)
        predicted = probabilities.argmax(1)
        frame = pd.DataFrame(
            {
                "path": predictions["paths"],
                "actual": [CLASSES[i] for i in predictions["labels"]],
                "prediction": [CLASSES[i] for i in predicted],
                "confidence": probabilities.max(1),
                "correct": predicted == predictions["labels"],
            }
        )
        for index, label in enumerate(CLASSES):
            frame[f"logit_{label}"] = predictions["logits"][:, index]
            frame[f"probability_{label}"] = probabilities[:, index]
            frame[f"calibrated_{label}"] = calibrated[:, index]
        frame.to_csv(self.output / f"{name}_predictions.csv", index=False)
        frame[~frame["correct"]].to_csv(self.output / f"{name}_errors.csv", index=False)
        return frame

    def compare(self, first, second, repeats=1000):
        if first["paths"] != second["paths"] or not np.array_equal(
            first["labels"], second["labels"]
        ):
            raise ValueError(
                "Perbandingan harus memakai gambar dan label dalam urutan yang sama."
            )
        labels = first["labels"]
        a, b = first["logits"].argmax(1), second["logits"].argmax(1)
        rng = np.random.default_rng(self.seed)
        strata = [np.flatnonzero(labels == label) for label in np.unique(labels)]
        deltas = []
        for _ in range(repeats):
            index = np.concatenate([rng.choice(group, len(group)) for group in strata])
            scores = [
                f1_score(
                    labels[index],
                    p[index],
                    labels=range(3),
                    average="macro",
                    zero_division=0,
                )
                for p in (a, b)
            ]
            deltas.append(scores[1] - scores[0])
        return {
            "delta_macro_f1_second_minus_first_ci95": np.quantile(
                deltas, [0.025, 0.975]
            ).tolist(),
            "repeats": repeats,
            "note": "Bootstrap gambar; korelasi sesi dan variasi seed training belum tercakup.",
        }

    def plot(self, report):
        figure, axes = plt.subplots(2, 3, figsize=(14, 8))
        matrix = np.array(report["confusion_matrix"])
        for axis, normalized in zip(axes[0, :2], (False, True)):
            values = (
                matrix / np.maximum(matrix.sum(1, keepdims=True), 1)
                if normalized
                else matrix
            )
            axis.imshow(values, cmap="Blues")
            for row in range(3):
                for col in range(3):
                    axis.text(
                        col,
                        row,
                        f"{values[row, col]:.2f}"
                        if normalized
                        else str(values[row, col]),
                        ha="center",
                    )
            axis.set(
                xticks=range(3),
                yticks=range(3),
                xticklabels=CLASSES,
                yticklabels=CLASSES,
                xlabel="Prediksi",
                ylabel="Label asli",
                title="Confusion matrix (proporsi)"
                if normalized
                else "Confusion matrix",
            )
        for label, curve in report["curves"].items():
            if curve["available"]:
                axes[0, 2].plot(
                    curve["fpr"], curve["tpr"], label=f"{label}: {curve['roc_auc']:.3f}"
                )
                axes[1, 0].plot(
                    curve["recall"],
                    curve["precision"],
                    label=f"{label}: {curve['average_precision']:.3f}",
                )
        axes[0, 2].plot([0, 1], [0, 1], "--", color="gray")
        axes[0, 2].set(
            title="ROC one-vs-rest",
            xlabel="False positive rate",
            ylabel="True positive rate",
        )
        axes[1, 0].set(title="Precision–recall", xlabel="Recall", ylabel="Precision")
        for axis in (axes[0, 2], axes[1, 0]):
            if axis.lines:
                axis.legend(fontsize=8)
        for label, current in (
            ("Awal", report),
            ("Kalibrasi validation", report.get("calibrated", report)),
        ):
            bins = [item for item in current["calibration"]["bins"] if item["count"]]
            axes[1, 1].plot(
                [item["confidence"] for item in bins],
                [item["accuracy"] for item in bins],
                "o-",
                label=label,
            )
        axes[1, 1].plot([0, 1], [0, 1], "--", color="gray")
        axes[1, 1].set(
            title="Reliability diagram", xlabel="Confidence", ylabel="Akurasi"
        )
        axes[1, 1].legend(fontsize=8)
        bins = report["calibration"]["bins"]
        axes[1, 2].bar(
            [item["lower"] + 0.05 for item in bins],
            [item["count"] for item in bins],
            width=0.09,
        )
        axes[1, 2].set(
            title="Distribusi confidence", xlabel="Confidence", ylabel="Gambar"
        )
        figure.suptitle(self.model.architecture)
        figure.tight_layout()
        figure.savefig(self.output / "diagnostics.png", dpi=130)
        return figure

    @torch.inference_mode()
    def cpu_latency(self, photo, repeats=30):
        self.model.cpu().eval()
        batch = image_transform()(photo).unsqueeze(0)
        for _ in range(5):
            self.model(batch)
        durations = []
        for _ in range(repeats):
            start = time.perf_counter()
            self.model(batch)
            durations.append((time.perf_counter() - start) * 1000)
        return {
            "median_ms": float(np.median(durations)),
            "p95_ms": float(np.quantile(durations, 0.95)),
            "repeats": repeats,
            "scope": "CPU forward saja; satu input sudah diproses",
        }

    def explain(self, photo, samples=256):
        from lime.lime_image import LimeImageExplainer
        from skimage.segmentation import mark_boundaries

        # LIME mengubah input yang sudah di-resize/crop; jangan lakukan crop kedua kali.
        from torchvision import transforms

        prepared = np.asarray(
            transforms.CenterCrop(224)(transforms.Resize(256)(photo.convert("RGB")))
        )
        normalize = transforms.Compose(
            [
                transforms.ToTensor(),
                transforms.Normalize((0.485, 0.456, 0.406), (0.229, 0.224, 0.225)),
            ]
        )
        self.model.cpu().eval()

        @torch.inference_mode()
        def predict(images):
            batch = torch.stack(
                [normalize(np.array(image, copy=True)) for image in images]
            )
            return self.model(batch).softmax(1).numpy()

        explanation = LimeImageExplainer(random_state=self.seed).explain_instance(
            prepared,
            predict,
            top_labels=1,
            num_samples=samples,
            batch_size=16,
            hide_color=0,
            random_seed=self.seed,
        )
        image, mask = explanation.get_image_and_mask(
            explanation.top_labels[0],
            positive_only=False,
            num_features=8,
            hide_rest=False,
        )
        figure, axis = plt.subplots(figsize=(6, 5))
        axis.imshow(mark_boundaries(image / 255.0, mask))
        axis.set_title(
            f"LIME: {CLASSES[explanation.top_labels[0]]}; R²={explanation.score:.3f}"
        )
        axis.axis("off")
        figure.savefig(self.output / "lime.png", dpi=130)
        return figure

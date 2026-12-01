"""Reproducible figures from measured predictions; PNG for Colab, SVG for reports."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, MaxNLocator
import numpy as np

from vehicle_data import CLASSES
from vehicle_model import load_rgb


COLORS = ("#0072B2", "#D55E00", "#009E73")
NAMES = {"cnn": "CNN", "mobilenet_v3_small": "MobileNetV3 Small"}


class ModelVisualizer:
    def __init__(self, output):
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=True)
        plt.rcParams.update(
            {
                "font.size": 10,
                "axes.spines.top": False,
                "axes.spines.right": False,
                "axes.titleweight": "semibold",
                "figure.facecolor": "white",
                "savefig.facecolor": "white",
            }
        )

    def save(self, figure, name):
        figure.set_layout_engine("constrained")
        for extension in ("png", "svg"):
            figure.savefig(
                self.output / f"{name}.{extension}", dpi=145, bbox_inches="tight"
            )
        return figure

    def distribution(self, data, raw_counts):
        audit = data.audit()
        fig, axes = plt.subplots(1, 2, figsize=(12, 4))
        x = np.arange(len(CLASSES))
        bottom = np.zeros(len(CLASSES))
        for split, color in zip(("train", "val", "test"), COLORS):
            count = np.array([audit["counts"][split][name] for name in CLASSES])
            bars = axes[0].bar(x, count, bottom=bottom, color=color, label=split)
            axes[0].bar_label(
                bars, labels=count, label_type="center", color="white", fontsize=9
            )
            bottom += count
        axes[0].set(
            xticks=x,
            xticklabels=CLASSES,
            ylabel="Jumlah gambar",
            title="Komposisi kelas dan split",
        )
        axes[0].legend(
            ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.18), frameon=False
        )
        original = np.array([raw_counts[name] for name in CLASSES])
        excluded = original - bottom
        bars = axes[1].bar(x, original, color="#DCE2E6", label="Awal")
        axes[1].bar_label(bars, padding=3, fontsize=9)
        bars = axes[1].bar(x, bottom, color=COLORS[0], label="Dipakai")
        axes[1].bar_label(bars, label_type="center", color="white")
        axes[1].set(
            xticks=x,
            xticklabels=[
                f"{name}\nDikeluarkan: {int(n)}" for name, n in zip(CLASSES, excluded)
            ],
            ylabel="Jumlah gambar",
            title="Audit penyaringan sebelum split",
            ylim=(0, max(original) * 1.18),
        )
        axes[1].legend(frameon=False)
        fig.suptitle(
            f"Dataset aktual: {int(bottom.sum()):,} gambar digunakan dari {int(original.sum()):,}"
        )
        return self.save(fig, "01_audit_dataset")

    def history(self, histories, *, archived=True):
        fig, axes = plt.subplots(1, 3, figsize=(13, 3.8))
        for (name, history), color in zip(histories.items(), COLORS):
            epochs = [row["epoch"] for row in history]
            for axis, key, title in zip(
                axes,
                ("train_loss", "val_macro_f1", "val_accuracy"),
                ("Loss train", "Macro-F1 validation", "Accuracy validation"),
            ):
                axis.plot(
                    epochs,
                    [row[key] for row in history],
                    "o-",
                    color=color,
                    label=NAMES[name],
                )
                axis.set(title=title, xlabel="Epoch")
                axis.xaxis.set_major_locator(MaxNLocator(integer=True))
                if len(epochs) == 1:
                    axis.set_xlim(epochs[0] - 0.5, epochs[0] + 0.5)
                    axis.set_xticks(epochs)
            for axis in axes[1:]:
                axis.set_ylim(0, 1.05)
                axis.yaxis.set_major_formatter(PercentFormatter(1))
        axes[0].legend(frameon=False, fontsize=8)
        fig.suptitle(
            "Arsip CPU satu epoch; belum cukup untuk menilai konvergensi"
            if archived
            else "Pelatihan baru: checkpoint dipilih pada validation"
        )
        return self.save(fig, "02_learning_curves")

    def confusion(self, reports):
        fig, axes = plt.subplots(
            len(reports), 2, figsize=(10, 4.1 * len(reports)), squeeze=False
        )
        for (name, report), row_axes in zip(reports.items(), axes):
            matrix = np.array(report["confusion_matrix"])
            support = matrix.sum(1, keepdims=True)
            normalized = np.divide(
                matrix,
                support,
                out=np.zeros_like(matrix, dtype=float),
                where=support != 0,
            )
            for axis, values, normalized_view in zip(
                row_axes, (matrix, normalized), (False, True)
            ):
                axis.imshow(
                    values,
                    cmap="Blues",
                    vmin=0,
                    vmax=1 if normalized_view else matrix.max(),
                )
                axis.set(
                    xticks=range(3),
                    xticklabels=CLASSES,
                    yticks=range(3),
                    yticklabels=[
                        f"{name} (n={int(n)})"
                        for name, n in zip(CLASSES, support[:, 0])
                    ],
                    xlabel="Prediksi",
                    ylabel="Label sebenarnya",
                    title=NAMES[name]
                    + (" · % tiap label" if normalized_view else " · jumlah"),
                )
                for (r, c), value in np.ndenumerate(values):
                    text = f"{value:.1%}" if normalized_view else str(value)
                    axis.text(
                        c,
                        r,
                        text,
                        ha="center",
                        va="center",
                        color="white" if value > values.max() * 0.55 else "#17212B",
                    )
        return self.save(fig, "03_confusion_matrices")

    def ranking_curves(self, reports):
        fig, axes = plt.subplots(
            len(reports), 2, figsize=(12, 4 * len(reports)), squeeze=False
        )
        for (name, report), row_axes in zip(reports.items(), axes):
            for (label, curve), color in zip(report["curves"].items(), COLORS):
                if not curve["available"]:
                    continue
                row_axes[0].plot(
                    curve["fpr"],
                    curve["tpr"],
                    color=color,
                    label=f"{label}: AUC {curve['roc_auc']:.3f}",
                )
                row_axes[1].step(
                    curve["recall"],
                    curve["precision"],
                    where="post",
                    color=color,
                    label=f"{label}: AP {curve['average_precision']:.3f}",
                )
                row_axes[1].axhline(
                    curve["prevalence"], color=color, ls=":", lw=0.8, alpha=0.65
                )
            row_axes[0].plot([0, 1], [0, 1], ls="--", color="#757575", lw=1)
            for axis in row_axes:
                axis.set(xlim=(-0.02, 1.02), ylim=(-0.02, 1.02))
                axis.legend(
                    loc="lower right" if axis is row_axes[0] else "lower left",
                    frameon=False,
                    fontsize=8,
                )
                axis.grid(alpha=0.15)
            row_axes[0].set(
                title=f"{NAMES[name]} · ROC one-vs-rest",
                xlabel="False positive rate",
                ylabel="True positive rate / recall",
            )
            row_axes[1].set(
                title=f"{NAMES[name]} · precision–recall",
                xlabel="Recall",
                ylabel="Precision",
            )
        fig.suptitle("Test set tetap · garis titik PR = prevalensi masing-masing kelas")
        return self.save(fig, "04_roc_precision_recall")

    def calibration(self, raw, calibrated, predictions):
        fig, axes = plt.subplots(len(raw), 2, figsize=(12, 4 * len(raw)), squeeze=False)
        for (name, report), row_axes in zip(raw.items(), axes):
            for source, color, label in (
                (report, COLORS[0], "Awal"),
                (calibrated[name], COLORS[1], "Temperature validation"),
            ):
                bins = [item for item in source["calibration"]["bins"] if item["count"]]
                row_axes[0].plot(
                    [b["confidence"] for b in bins],
                    [b["accuracy"] for b in bins],
                    "o-",
                    color=color,
                    label=f"{label}: ECE {source['calibration']['ece']:.3f}",
                )
            row_axes[0].plot([0, 1], [0, 1], "--", color="#757575", lw=1)
            row_axes[0].set(
                xlim=(0, 1),
                ylim=(0, 1),
                xlabel="Mean confidence per bin",
                ylabel="Accuracy per bin",
                title=f"{NAMES[name]} · reliability diagram",
            )
            row_axes[0].legend(frameon=False, fontsize=8)
            p = predictions[name].probabilities()
            correct = p.argmax(1) == predictions[name].labels
            for mask, color, label in (
                (correct, COLORS[0], "Benar"),
                (~correct, COLORS[1], "Salah"),
            ):
                row_axes[1].hist(
                    p[mask].max(1),
                    bins=np.linspace(0, 1, 11),
                    histtype="step",
                    lw=2,
                    color=color,
                    label=f"{label} (n={mask.sum()})",
                )
            row_axes[1].set(
                xlim=(0, 1),
                xlabel="Confidence awal",
                ylabel="Jumlah gambar",
                title=f"{NAMES[name]} · distribusi confidence",
            )
            row_axes[1].legend(frameon=False)
        fig.suptitle(
            "10 bin berlebar sama · kalibrasi di-fit hanya pada validation; dinilai pada test"
        )
        return self.save(fig, "05_calibration")

    def comparison(self, reports, latency, bootstrap):
        fig, axes = plt.subplots(1, 3, figsize=(13, 3.5))
        for index, (name, report) in enumerate(reports.items()):
            color = COLORS[index]
            accuracy = report["accuracy"]
            interval = report["accuracy_ci95"]
            axes[0].errorbar(
                accuracy,
                index,
                xerr=[[accuracy - interval["lower"]], [interval["upper"] - accuracy]],
                fmt="o",
                capsize=4,
                color=color,
            )
            interval = bootstrap[
                "first_macro_f1_ci95" if index == 0 else "second_macro_f1_ci95"
            ]
            axes[1].plot(interval, [index, index], color=color, lw=2)
            axes[1].scatter(report["macro_f1"], index, color=color)
            bars = axes[2].barh(index, latency[name]["median_ms"], color=color)
            axes[2].bar_label(bars, fmt="%.1f", padding=4)
        for axis in axes:
            axis.set_yticks(range(len(reports)), [NAMES[n] for n in reports])
            axis.invert_yaxis()
            axis.grid(axis="x", alpha=0.15)
        for axis in axes[:2]:
            axis.set_xlim(0, 1.03)
            axis.xaxis.set_major_formatter(PercentFormatter(1))
        axes[0].set(title="Accuracy · Wilson 95% CI", xlabel="Accuracy")
        axes[1].set(title="Macro-F1 · bootstrap 95% CI", xlabel="Macro-F1")
        axes[2].set(
            title="CPU forward · batch 1",
            xlabel="Median millisecond; 5 warmup, 30 repeats",
        )
        axes[2].set_xlim(0, max(v["median_ms"] for v in latency.values()) * 1.3)
        fig.suptitle("Checkpoint tetap · interval mengasumsikan gambar independen")
        return self.save(fig, "06_model_comparison")

    def errors(self, frame, root, architecture, limit=4):
        errors = (
            frame[~frame["correct"]].sort_values("score", ascending=False).head(limit)
        )
        if errors.empty:
            return None
        fig, axes = plt.subplots(
            1, len(errors), figsize=(3.3 * len(errors), 3.5), squeeze=False
        )
        for axis, (_, row) in zip(axes[0], errors.iterrows()):
            axis.imshow(load_rgb(Path(root) / row["path"]))
            axis.set_title(
                f"Label: {row['actual']}\nPrediksi: {row['prediction']} · {row['score']:.1%}",
                fontsize=9,
            )
            axis.axis("off")
        fig.suptitle(f"{NAMES[architecture]} · kesalahan dengan confidence tertinggi")
        return self.save(fig, f"07_errors_{architecture}")


class ImageModelExplainer:
    def __init__(self, model, architecture, seed=42):
        self.model = model.cpu().eval()
        self.architecture = architecture
        self.seed = seed

    def prepare(self, image):
        import torch
        from vehicle_model import inference_transform

        tensor = inference_transform(self.architecture)(image)
        mean = torch.tensor([0.485, 0.456, 0.406])[:, None, None]
        std = torch.tensor([0.229, 0.224, 0.225])[:, None, None]
        return ((tensor * std + mean).permute(1, 2, 0).numpy()).clip(0, 1)

    def predict(self, images):
        import torch

        with torch.inference_mode():
            batch = torch.from_numpy(np.asarray(images, dtype=np.float32)).permute(
                0, 3, 1, 2
            )
            mean = torch.tensor([0.485, 0.456, 0.406])[None, :, None, None]
            std = torch.tensor([0.229, 0.224, 0.225])[None, :, None, None]
            return self.model((batch - mean) / std).softmax(1).numpy()

    def explain(self, image, *, samples=256):
        from lime.lime_image import LimeImageExplainer
        from skimage.segmentation import slic

        if samples < 32:
            raise ValueError("Gunakan minimal 32 perturbasi LIME.")
        prepared = self.prepare(image)
        prediction = self.predict(prepared[None])[0]
        label = int(prediction.argmax())
        explanation = LimeImageExplainer(random_state=self.seed).explain_instance(
            prepared,
            self.predict,
            labels=(label,),
            top_labels=None,
            num_samples=samples,
            batch_size=16,
            hide_color=0,
            segmentation_fn=lambda image: slic(
                image, n_segments=48, compactness=10, sigma=1, start_label=0
            ),
            random_seed=self.seed,
            num_features=12,
        )
        return prepared, prediction, explanation

    def figure(self, image, visualizer, name, *, samples=256):
        prepared, probability, explanation = self.explain(image, samples=samples)
        from skimage.segmentation import mark_boundaries

        label = int(probability.argmax())
        weights = explanation.local_exp[label]
        signed = np.zeros(explanation.segments.shape)
        for segment, value in weights:
            signed[explanation.segments == segment] = value
        limit = max(float(np.abs(signed).max()), 1e-8)
        fig, axes = plt.subplots(1, 3, figsize=(13, 3.5))
        axes[0].imshow(prepared)
        axes[0].set_title(
            f"Input model 224×224\n{CLASSES[label]} · {probability[label]:.1%}"
        )
        axes[1].imshow(
            mark_boundaries(prepared, explanation.segments, color=(0.3, 0.3, 0.3))
        )
        overlay = axes[1].imshow(
            np.ma.masked_equal(signed, 0),
            cmap="RdBu",
            vmin=-limit,
            vmax=limit,
            alpha=0.65,
        )
        fig.colorbar(overlay, ax=axes[1], shrink=0.7, label="Koefisien lokal")
        axes[1].set_title(
            "Biru mendukung, merah menentang\nkelas prediksi pada surrogate LIME"
        )
        shown = sorted(weights, key=lambda pair: abs(pair[1]))[-8:]
        axes[2].barh(
            [str(i) for i, v in shown],
            [v for i, v in shown],
            color=[COLORS[0] if v >= 0 else COLORS[1] for i, v in shown],
        )
        axes[2].set(
            xlabel="Koefisien surrogate",
            ylabel="ID superpixel",
            title="Delapan kontribusi terbesar",
        )
        axes[2].axvline(0, color="#757575", lw=0.8)
        for axis in axes[:2]:
            axis.axis("off")
        fig.suptitle(
            f"{NAMES[self.architecture]} · {samples} perturbasi · local R²={explanation.score:.3f}; penjelasan aproksimasi"
        )
        visualizer.save(fig, f"08_lime_{name}")
        np.savez_compressed(
            visualizer.output / f"lime_{name}.npz",
            segments=explanation.segments,
            coefficients=signed,
            probabilities=probability,
        )
        (visualizer.output / f"lime_{name}.json").write_text(
            json.dumps(
                {
                    "seed": self.seed,
                    "samples": samples,
                    "target": CLASSES[label],
                    "local_r2": float(explanation.score),
                    "weights": [[int(i), float(v)] for i, v in weights],
                }
            ),
            encoding="utf-8",
        )
        return fig

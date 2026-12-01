import json
from pathlib import Path

import numpy as np
from PIL import Image
import pytest
import torch

from research.classification import (
    ClassificationEvaluator,
    PredictionSet,
    TrainingConfig,
)
from research.visualization import ImageModelExplainer
from vehicle_model import build_model, inference_transform


def predictions(labels, logits=None):
    return PredictionSet(
        [f"image_{i}.png" for i in range(len(labels))],
        np.array(labels),
        np.array(logits if logits is not None else np.eye(3)[labels] * 1000),
    )


def test_perfect_probabilities_include_confidence_one_and_empty_bins():
    report = ClassificationEvaluator().report(predictions([0, 1, 2]))
    assert report["accuracy"] == 1
    assert report["macro_f1"] == 1
    assert report["calibration"]["bins"][-1]["count"] == 3
    assert report["calibration"]["ece"] == 0
    assert report["calibration"]["brier_multiclass"] == 0
    assert (
        0
        < report["accuracy_ci95"]["lower"]
        < report["accuracy_ci95"]["upper"]
        <= 1.00000001
    )
    json.dumps(report, allow_nan=False)


def test_tensorboard_writes_events_in_deep_project_directories(tmp_path):
    from torch.utils.tensorboard import SummaryWriter
    from research.classification import tensorboard_directory

    directory = tmp_path.joinpath(*["nested_" + "x" * 38] * 4)
    with SummaryWriter(tensorboard_directory(directory)) as writer:
        writer.add_scalar("loss", 0.25, 1)
    assert list(Path(tensorboard_directory(directory)).glob("events.out.tfevents.*"))
    from research.artifacts import ExperimentArchive
    import zipfile

    with zipfile.ZipFile(ExperimentArchive(tmp_path).write()) as archive:
        assert any("events.out.tfevents." in name for name in archive.namelist())


def test_absent_class_curves_are_unavailable_and_errors_have_support():
    report = ClassificationEvaluator().report(
        predictions([0, 0], [[0, 2, 1], [0, 2, 1]])
    )
    assert not any(curve["available"] for curve in report["curves"].values())
    assert report["per_class"]["bus"]["support"] == 2
    assert report["accuracy"] == 0
    assert report["balanced_accuracy"] == 0


def test_temperature_is_positive_preserves_argmax_and_improves_validation_nll():
    evaluator = ClassificationEvaluator()
    validation = predictions([0, 1, 2], [[8, 1, 0], [9, 1, 0], [0, 1, 8]])
    temperature = evaluator.fit_temperature(validation)
    assert temperature > 0
    np.testing.assert_array_equal(
        validation.probabilities().argmax(1),
        validation.probabilities(temperature).argmax(1),
    )
    assert (
        evaluator.report(validation, temperature=temperature)["calibration"]["nll"]
        <= evaluator.report(validation)["calibration"]["nll"]
    )
    with pytest.raises(ValueError):
        validation.probabilities(0)


def test_paired_bootstrap_is_reproducible_and_rejects_misalignment():
    first = predictions([0, 1, 2, 0, 1, 2])
    evaluator = ClassificationEvaluator()
    a = evaluator.paired_bootstrap(first, first, repeats=25)
    assert a == evaluator.paired_bootstrap(first, first, repeats=25)
    assert a["delta_second_minus_first_ci95"] == [0, 0]
    wrong = predictions([0, 1, 2, 0, 1, 2])
    wrong.paths.reverse()
    with pytest.raises(ValueError, match="urutan"):
        evaluator.paired_bootstrap(first, wrong, repeats=25)


def test_prediction_export_has_all_rows_and_probabilities(tmp_path):
    result = predictions([0, 1, 2], [[5, 1, 0], [5, 1, 0], [0, 1, 5]])
    frame = result.save(tmp_path / "predictions.csv")
    assert len(frame) == 3
    assert frame["correct"].tolist() == [True, False, True]
    np.testing.assert_allclose(frame.filter(like="probability_").sum(axis=1), 1)
    with pytest.raises(ValueError):
        PredictionSet(["same", "same"], np.array([0, 1]), np.zeros((2, 3)))


@pytest.mark.parametrize("architecture", ["cnn", "mobilenet_v3_small"])
def test_lime_uses_exact_inference_crop_without_second_resize(architecture):
    torch.set_num_threads(2)
    torch.manual_seed(7)
    model = build_model(architecture).eval()
    image = Image.fromarray(
        np.random.default_rng(1).integers(0, 256, (255, 360, 3), dtype=np.uint8)
    )
    explainer = ImageModelExplainer(model, architecture)
    prepared = explainer.prepare(image)
    with torch.inference_mode():
        expected = (
            model(inference_transform(architecture)(image)[None]).softmax(1).numpy()
        )
    np.testing.assert_allclose(
        explainer.predict(prepared[None]), expected, rtol=1e-5, atol=1e-6
    )


def test_oop_trainer_checkpoint_remains_compatible(tmp_path):
    from vehicle_data import CLASSES, prepare_manifest
    from vehicle_model import load_checkpoint
    from research.classification import ClassificationDataModule, ClassificationTrainer

    data = tmp_path / "data"
    for label_index, label in enumerate(CLASSES):
        (data / label).mkdir(parents=True)
        for index in range(10):
            Image.new("RGB", (36, 40), (label_index * 70, index * 20, 30)).save(
                data / label / f"{index}.png"
            )
    manifest = tmp_path / "manifest.csv"
    prepare_manifest(data, manifest, 42)
    module = ClassificationDataModule(data, manifest)
    with pytest.raises(ValueError, match="train"):
        module.loader("test", "cnn", seed=42)
    trainer = ClassificationTrainer(
        module,
        TrainingConfig(
            "cnn",
            tmp_path / "run",
            epochs=1,
            batch_size=8,
            device="cpu",
            tensorboard=True,
        ),
    )
    checkpoint = trainer.fit()
    model, metadata = load_checkpoint(checkpoint)
    assert metadata["best_epoch"] == 1
    assert metadata["manifest_sha256"] == module.fingerprint
    assert list((tmp_path / "run" / "tensorboard").rglob("events.out.tfevents.*"))
    assert len(trainer.history) == 1


def test_ocr_reports_missing_end_to_end_annotations_as_unavailable():
    from research.metrics import OCRBenchmark

    rows = [
        {
            "plate_text": "dk 1234 abc",
            "prediction": "DK1234ABC",
            "track_id": 1,
            "confidence": 0.9,
        },
        {
            "plate_text": "DK1234ABC",
            "prediction": "dk 1234 abc",
            "track_id": 1,
            "confidence": 0.8,
        },
    ]
    report = OCRBenchmark().evaluate(rows)
    assert report["end_to_end_rate"] is None
    assert report["end_to_end_coverage"]["annotated"] == 0
    assert report["track_consensus"]["exact_plate_match"] == 1
    rows[0].update({key: True for key in OCRBenchmark.STAGES})
    report = OCRBenchmark().evaluate(rows)
    assert report["end_to_end_rate"] == 1
    assert report["end_to_end_coverage"]["fraction"] == 0.5
    rows[0]["confidence"] = float("nan")
    with pytest.raises(ValueError, match="Confidence"):
        OCRBenchmark().evaluate(rows)


def test_detection_counts_duplicate_wrong_class_and_missing_objects():
    from research.metrics import DetectionEvaluator

    box = [0, 0, 100, 100]
    records = [
        {
            "truth": [
                {"label": "plate", "box": box},
                {"label": "plate", "box": [200, 0, 300, 100]},
            ],
            "predictions": [
                {"label": "plate", "box": box, "score": 0.9},
                {"label": "plate", "box": box, "score": 0.8},
                {"label": "car", "box": box, "score": 0.9},
                {"label": "plate", "box": [200, 0, 300, 100], "score": 0.4},
            ],
        }
    ]
    point = DetectionEvaluator().evaluate(records)["operating_point"]
    assert (
        point["true_positives"],
        point["false_positives"],
        point["false_negatives"],
    ) == (1, 2, 1)
    assert point["precision"] == pytest.approx(1 / 3)
    assert point["recall"] == 0.5
    assert point["f1"] == pytest.approx(0.4)

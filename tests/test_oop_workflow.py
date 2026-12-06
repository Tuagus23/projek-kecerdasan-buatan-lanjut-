"""Kontrak implementasi baru: data aman, checkpoint cocok, dan alur dapat dijalankan."""

import copy
import json

import numpy as np
import pytest
import torch
from PIL import Image

from lajur_oop.annotations import AnnotationData, AttributeTrainer, PlateTrainer
from lajur_oop.benchmarks import DetectionBenchmark, OCRBenchmark
from lajur_oop.data import (
    CLASSES,
    DatasetManager,
    DriveDataset,
    ExperimentConfig,
    image_path,
    split_by_group,
)
from lajur_oop.evaluation import ClassifierEvaluator
from lajur_oop.models import VehicleClassifier
from lajur_oop.training import ClassifierTrainer
from lajur_oop.verification import SyntheticVerifier, plate_syntax
from lajur_oop.vision import PlateReader, VehicleAnalyzer


@pytest.fixture
def dataset(tmp_path):
    root = tmp_path / "images"
    rng = np.random.default_rng(7)
    for label in CLASSES:
        (root / label).mkdir(parents=True)
        for index in range(15):
            Image.fromarray(rng.integers(0, 256, (40, 60, 3), dtype=np.uint8)).save(
                root / label / f"{index}.png"
            )
    return DatasetManager(root, tmp_path / "manifest.json").prepare()


def test_manifest_reuses_split_reports_exclusions_and_detects_changed_data(dataset):
    duplicate = dataset.root / "bus" / "duplicate.png"
    duplicate.write_bytes((dataset.root / "bus" / "0.png").read_bytes())
    generated = dataset.root / "bus" / "aug_1_0.png"
    generated.write_bytes(duplicate.read_bytes())
    (dataset.root / "car" / "broken.jpg").write_bytes(b"broken")
    data = DatasetManager(
        dataset.root, dataset.manifest.with_name("new.json")
    ).prepare()
    assert len(data.rows) == 45
    assert {row["reason"] for row in data.excluded} == {
        "duplikat identik",
        "augmentasi arsip",
        "gambar korup",
    }
    reloaded = DatasetManager(data.root, data.manifest).prepare()
    assert data.rows == reloaded.rows
    assert data.fingerprint == reloaded.fingerprint
    for split in ("train", "val", "test"):
        assert {row["label"] for row in data.rows if row["split"] == split} == set(
            CLASSES
        )
    Image.new("RGB", (40, 60), "red").save(dataset.root / "bus" / "0.png")
    with pytest.raises(ValueError, match="berubah"):
        DatasetManager(data.root, data.manifest).prepare()
    with pytest.raises(ValueError):
        image_path(dataset.root, "../../outside.png")


def test_groups_join_transitive_duplicate_images_before_splitting():
    rows = [
        {"path": "a1", "group": "a", "sha256": "one"},
        {"path": "b1", "group": "b", "sha256": "one"},
        {"path": "b2", "group": "b", "sha256": "two"},
        {"path": "c1", "group": "c", "sha256": "two"},
        *[{"path": str(i), "group": str(i), "sha256": str(i)} for i in range(9)],
    ]
    result = split_by_group(rows, 42)
    assert len({row["split"] for row in result if row["group"] in ("a", "b", "c")}) == 1
    assert result == split_by_group(rows, 42)


def test_small_dataset_reserves_one_group_per_class_in_each_split():
    rows = [
        {
            "path": f"{label}/{index}",
            "label": label,
            "group": f"{label}/{index}",
            "sha256": f"{label}/{index}",
        }
        for label in CLASSES
        for index in range(3)
    ]
    result = split_by_group(rows, 42)
    for label in CLASSES:
        assert {row["split"] for row in result if row["label"] == label} == {
            "train",
            "val",
            "test",
        }


def test_archive_rejects_traversal_and_symlinks(tmp_path):
    import zipfile

    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr("../outside", "bad")
    with pytest.raises(ValueError, match="aman"):
        DriveDataset("unused").extract(archive, tmp_path / "extract")
    assert not (tmp_path / "outside").exists()


@pytest.mark.parametrize("architecture", ["cnn", "mobilenet_v3_small"])
def test_training_roundtrip_calibration_and_exports(dataset, tmp_path, architecture):
    torch.set_num_threads(2)
    config = ExperimentConfig(tmp_path / "models", epochs=1, batch_size=8)
    trainer = ClassifierTrainer(dataset, config, architecture, pretrained=False)
    checkpoint = trainer.fit()
    model, metadata = VehicleClassifier.load(
        checkpoint, fingerprint=dataset.fingerprint
    )
    assert metadata["best_epoch"] == 1
    assert "optimizer_state" in metadata
    photo = Image.open(dataset.root / "car" / "0.png").convert("RGB")
    result = model.predict(photo)
    assert sum(result["probabilities"].values()) == pytest.approx(1)
    with pytest.raises(ValueError, match="manifest"):
        VehicleClassifier.load(checkpoint, fingerprint="wrong")
    evaluator = ClassifierEvaluator(
        checkpoint, tmp_path / "evaluation", dataset.fingerprint
    )
    report = evaluator.evaluate(dataset, batch_size=8, bootstrap=10)
    assert report["samples"] == sum(row["split"] == "test" for row in dataset.rows)
    assert report["calibrated"]["macro_f1"] == report["macro_f1"]
    assert 0 < evaluator.temperature
    assert len(list(evaluator.output.glob("*.csv"))) == 2
    json.dumps(report, allow_nan=False)
    figure = evaluator.plot(report)
    import matplotlib.pyplot as plt

    plt.close(figure)
    same = evaluator.compare(evaluator.predictions, evaluator.predictions, repeats=10)
    assert same["delta_macro_f1_second_minus_first_ci95"] == [0, 0]
    wrong = copy.deepcopy(evaluator.predictions)
    wrong["paths"].reverse()
    with pytest.raises(ValueError, match="urutan"):
        evaluator.compare(evaluator.predictions, wrong, repeats=10)


def test_confidence_one_missing_class_and_invalid_temperature():
    evaluator = object.__new__(ClassifierEvaluator)
    evaluator.seed = 42
    predictions = {"labels": np.array([0, 1, 2]), "logits": np.eye(3) * 1000}
    report = evaluator.report(predictions, bootstrap=0)
    assert report["calibration"]["bins"][-1]["count"] == 3
    assert report["calibration"]["ece"] == 0
    assert report["macro_f1"] == 1
    absent = evaluator.report(
        {"labels": np.array([0]), "logits": np.array([[1, 0, 0]])}, bootstrap=0
    )
    assert not any(curve["available"] for curve in absent["curves"].values())
    with pytest.raises(ValueError):
        evaluator.report(predictions, temperature=float("nan"))


def detection(nrkb="DK1234ABC", box=None, label="car"):
    return {
        "label": label,
        "score": 0.99,
        "box": box or [0, 0, 50, 50],
        "plate": {**plate_syntax(nrkb), "confidence": 0.9, "detector_confidence": None},
    }


def test_ocr_and_detection_benchmarks_cover_failures():
    rows = [
        {
            "plate_text": "DK1234ABC",
            "prediction": text,
            "confidence": 0.9,
            "quality_flags": ["night"],
        }
        for text in ["DK1234ABC", "DK1234ABC", "DK9999ABC"]
    ]
    result = OCRBenchmark().evaluate(rows)
    assert result["overall"]["exact_plate_match"] == pytest.approx(2 / 3)
    assert result["end_to_end"]["success_rate"] is None
    with pytest.raises(ValueError):
        OCRBenchmark().evaluate([])
    benchmark = DetectionBenchmark()
    perfect = [
        {
            "target_boxes": [[0, 0, 10, 10]],
            "predicted_boxes": [[0, 0, 10, 10]],
            "scores": [0.9],
        }
    ]
    assert benchmark.evaluate(perfect)["ap50_95"] == 1
    false_first = [
        {
            "target_boxes": [[0, 0, 10, 10]],
            "predicted_boxes": [[20, 20, 30, 30], [0, 0, 10, 10]],
            "scores": [0.99, 0.9],
        }
    ]
    assert benchmark.evaluate(false_first)["ap50"] == 0.5
    assert (
        benchmark.evaluate(
            [{"target_boxes": [[0, 0, 10, 10]], "predicted_boxes": [], "scores": []}]
        )["ap50"]
        == 0
    )


def test_ocr_batch_runs_inference_and_matches_ground_truth_boxes(tmp_path):
    Image.new("RGB", (100, 100)).save(tmp_path / "test.png")

    class FakeAnalyzer:
        def image(self, photo):
            return {
                "objects": [
                    {
                        **detection(box=[10, 10, 80, 80]),
                        "plate": {**detection()["plate"], "box": [5, 5, 25, 20]},
                    }
                ]
            }

    rows = [
        {
            "path": "test.png",
            "plate_text": "DK1234ABC",
            "vehicle_type": "car",
            "vehicle_bbox": [10, 10, 80, 80],
            "plate_bbox": [15, 15, 35, 30],
        }
    ]
    results = OCRBenchmark().run(tmp_path, rows, FakeAnalyzer())
    assert results[0]["prediction"] == "DK1234ABC"
    assert results[0]["vehicle_detected"]
    assert results[0]["plate_localized"]
    assert OCRBenchmark().evaluate(results)["overall"]["cer"] == 0
    with pytest.raises(ValueError, match="evaluasi"):
        OCRBenchmark().run(tmp_path, [{**rows[0], "split": "train"}], FakeAnalyzer())


def test_verification_never_treats_missing_nan_or_text_score_as_plate_evidence():
    verifier = SyntheticVerifier()
    for score in [None, float("nan"), float("inf"), "0.99", -1, 1.1]:
        result = verifier.verify(
            "DK1234ABC", ocr_score=0.99, vehicle_score=0.99, plate_score=score
        )
        assert result["decision"] == "REVIEW"
    assert verifier.verify("DK1234ABC", confirmed=True)["decision"] == "MATCH"
    assert verifier.verify("DK1234ABC", confirmed=True)["official"] is False
    assert (
        verifier.verify("DK1234ABC", confirmed=True, observed={"vehicle_type": "bus"})[
            "decision"
        ]
        == "REVIEW"
    )
    assert not plate_syntax("DK12@ABC")["valid"]
    assert plate_syntax("DK 12 OBC")["nrkb"] == "DK12OBC"


def test_plate_reader_combines_tokens_and_returns_crop_evidence():
    class FakeOCR:
        def readtext(self, *args, **kwargs):
            return [
                ([[0, 0], [40, 0], [40, 20], [0, 20]], "DK", 0.9),
                ([[45, 0], [150, 0], [150, 20], [45, 20]], "1234 ABC", 0.95),
            ]

    reader = PlateReader()
    reader.reader = FakeOCR()
    result = reader.read(Image.new("RGB", (300, 100)))
    assert result["nrkb"] == "DK1234ABC"
    assert result["detector_confidence"] is None
    assert result["evidence"].startswith("data:image/jpeg;base64,")


def test_analyzer_composition_on_photo():
    class FakeDetector:
        def predict(self, photo):
            return [
                {key: value for key, value in detection().items() if key != "plate"}
            ]

    class FakeReader:
        def read(self, photo):
            return detection()["plate"]

    analyzer = VehicleAnalyzer(FakeDetector(), FakeReader())
    assert (
        analyzer.image(Image.new("RGB", (64, 64)))["objects"][0]["verification"][
            "decision"
        ]
        == "REVIEW"
    )


def test_annotation_trainers_and_external_leakage(dataset, tmp_path):
    annotations = []
    for index, row in enumerate(dataset.rows):
        annotations.append(
            {
                "path": row["path"],
                "group": row["group"],
                "vehicle_bbox": [0, 0, 60, 40],
                "plate_bbox": [5, 5, 30, 20],
                "make": "A" if index % 2 else "B",
                "model": "X" if index % 2 else "Y",
                "color": "black" if index % 2 else "white",
            }
        )
    source = tmp_path / "annotations.jsonl"
    source.write_text("\n".join(map(json.dumps, annotations)), encoding="utf-8")
    data = AnnotationData(dataset.root, source).prepare(
        tmp_path / "annotations_manifest.jsonl"
    )
    with pytest.raises(ValueError, match="tumpang tindih"):
        data.check_external(data)
    config = ExperimentConfig(tmp_path / "annotated_models", epochs=1, batch_size=8)
    trainer = AttributeTrainer(data, config, pretrained=False)
    checkpoint = trainer.fit()
    assert checkpoint.exists()
    assert set(trainer.evaluate(data.split("test"))) == {"make", "model", "color"}
    plate = PlateTrainer(
        data,
        ExperimentConfig(tmp_path / "plates", epochs=1, batch_size=8),
        pretrained=False,
    )
    checkpoint = plate.fit()
    assert checkpoint.exists()
    assert plate.evaluate(data.split("test"))["available"]


def test_generated_notebook_is_self_contained_and_compiles(tmp_path):
    from scripts.build_oop_notebook import build

    notebook = build(tmp_path / "notebook.ipynb")
    source = "\n\n".join(
        cell.source for cell in notebook.cells if cell.cell_type == "code"
    )
    compile(source, "generated_notebook", "exec")
    assert "from ." not in source
    assert "from research" not in source
    assert "BUNDLE_DRIVE_ID" not in source
    for removed in ("VIDEO_UJI", "VideoAnalyzer", "VehicleTracker", "synthetic_video"):
        assert removed not in "\n".join(cell.source for cell in notebook.cells)
    assert "def box_iou(" in source
    for name in (
        "DatasetManager",
        "ClassifierTrainer",
        "VehicleAnalyzer",
        "PlateTrainer",
    ):
        assert f"class {name}" in source

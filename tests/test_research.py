import json
from datetime import date
from pathlib import Path
from unittest.mock import Mock

import pytest
import torch
from fastapi.testclient import TestClient
from PIL import Image

from research.data import load_manifest, read_annotations, split_annotations, validate_splits
from research.metrics import classification_metrics, detection_metrics, edit_distance, ocr_metrics
from research.tracking import TemporalTracker
from research.verification import VerificationService, normalize_plate, plate_syntax


def test_plate_normalization_preserves_ambiguous_characters():
    assert normalize_plate(" dk 1234 abc ") == "DK1234ABC"
    assert not plate_syntax("DK12O4ABC")["valid"]
    assert not plate_syntax("DK")["valid"]
    assert plate_syntax("B1234ABC")["valid"]
    assert not plate_syntax("B1234ABC")["bali"]


def test_verification_requires_full_evidence_or_human_confirmation():
    service = VerificationService()
    assert service.verify("DK1234ABC", confidence=0.99, vehicle_confidence=0.99)["decision"] == "REVIEW"
    assert service.verify("DK1234ABC", confidence=0.99, vehicle_confidence=0.99, plate_confidence=0.9)["decision"] == "MATCH"
    assert service.verify("DK1234ABC", confirmed=True)["decision"] == "MATCH"
    assert service.verify("DK9999QQQ", confirmed=True)["decision"] == "NO_MATCH"
    assert service.verify("B1234ABC", confirmed=True)["decision"] == "REVIEW"


def test_annual_status_is_independent_of_stnk():
    result = VerificationService().verify("DK5678XYZ", confirmed=True, today=date(2026, 11, 30))
    assert result["record"]["annual_tax_status"] == "OVERDUE"
    assert result["record"]["stnk_status"] == "VALID"
    result = VerificationService().verify("DK9012BUS", confirmed=True, today=date(2026, 11, 30))
    assert result["record"]["annual_tax_status"] == "ACTIVE"
    assert result["record"]["stnk_status"] == "EXPIRED"
    assert result["official"] is False


def test_mismatch_is_review_and_does_not_mutate_synthetic_database():
    service = VerificationService()
    result = service.verify("DK1234ABC", confirmed=True, observed={"vehicle_type": "truck"})
    assert result["decision"] == "REVIEW"
    assert result["mismatches"] == ["vehicle_type"]
    result["record"]["make"] = "changed"
    assert service.verify("DK1234ABC", confirmed=True)["record"]["make"] == "Toyota"


def object_at(left, label="car", nrkb="DK1234ABC", confidence=0.9):
    return {"label": label, "box": [left, 0, left + 100, 100], "plate": {"valid": True, "nrkb": nrkb, "confidence": confidence}}


def test_tracking_voting_does_not_merge_different_vehicle_types_or_stale_tracks():
    tracker = TemporalTracker()
    first = tracker.update([object_at(0)], 0)[0]
    second = tracker.update([object_at(5, nrkb="DK1284ABC", confidence=0.4)], 1)[0]
    third = tracker.update([object_at(8)], 2)[0]
    assert first["track_id"] == second["track_id"] == third["track_id"]
    assert third["consensus"]["nrkb"] == "DK1234ABC"
    assert third["consensus"]["count"] == 2
    assert tracker.update([object_at(8, label="bus")], 2.1)[0]["track_id"] != first["track_id"]
    assert tracker.update([object_at(8)], 10)[0]["track_id"] != first["track_id"]


def test_tracker_assigns_each_object_once():
    tracker = TemporalTracker()
    tracker.update([object_at(0), object_at(200)], 0)
    objects = tracker.update([object_at(5), object_at(205)], 1)
    assert len({item["track_id"] for item in objects}) == 2


def test_group_split_joins_transitive_duplicates():
    rows = [{"path": str(i), "group": group, "sha256": digest} for i, (group, digest) in enumerate(
        [("a", "1"), ("b", "1"), ("b", "2"), ("c", "2"), ("d", "3"), ("e", "4"), ("f", "5")])]
    split = split_annotations(rows)
    assert len({row["split"] for row in split[:4]}) == 1
    assert {row["split"] for row in split} == {"train", "validation", "test"}
    validate_splits(split)


def test_leakage_checks_group_hash_and_path():
    for field in ("group", "sha256", "path"):
        rows = [{"path": "a", "group": "a", "sha256": "a", "split": "train"},
                {"path": "b", "group": "b", "sha256": "b", "split": "test"}]
        rows[1][field] = rows[0][field]
        with pytest.raises(ValueError, match="Kebocoran"):
            validate_splits(rows)


def test_annotations_reject_traversal_bad_boxes_and_changed_images(tmp_path):
    Image.new("RGB", (10, 10)).save(tmp_path / "a.png")
    path = tmp_path / "annotations.jsonl"
    path.write_text(json.dumps({"path": "../a.png", "group": "a"}))
    with pytest.raises(ValueError): read_annotations(path, tmp_path)
    path.write_text(json.dumps({"path": "a.png", "group": "a", "plate_bbox": [0, 0, 20, 20]}))
    with pytest.raises(ValueError): read_annotations(path, tmp_path)
    path.write_text(json.dumps({"path": "a.png", "group": "a"}))
    rows = read_annotations(path, tmp_path)
    rows[0]["split"] = "train"
    path.write_text(json.dumps(rows[0]))
    Image.new("RGB", (10, 10), "red").save(tmp_path / "a.png")
    with pytest.raises(ValueError, match="berubah"): load_manifest(path, tmp_path)


def test_ocr_metrics_count_missing_predictions_and_insertions():
    assert edit_distance("DK1234ABC", "DK1234A8C") == 1
    report = ocr_metrics([{"plate_text": "DK1234ABC", "prediction": "DK1234A8C"}, {"plate_text": "DK1234ABC", "prediction": ""}])
    assert report["exact_plate_match"] == 0
    assert report["cer"] == pytest.approx(10 / 18)
    with pytest.raises(ValueError): ocr_metrics([])


def test_metrics_do_not_reward_duplicate_detections_and_include_unknown():
    report = classification_metrics(["car", "bus"], ["unknown", "bus"], ["bus", "car"])
    assert report["accuracy"] == 0.5
    report = detection_metrics([{"truth": [{"label": "plate", "box": [0, 0, 10, 10]}],
                                 "predictions": [{"label": "plate", "box": [20, 20, 30, 30], "score": 0.99},
                                                 {"label": "plate", "box": [0, 0, 10, 10], "score": 0.9}]}])
    assert report["map50"] == pytest.approx(0.5)


def test_api_contract_validation_and_explicit_confirmation():
    import api
    with TestClient(api.app) as client:
        assert client.get("/").json()["service"] == "Lajur research API"
        assert client.get("/api/health").json()["official_connected"] is False
        assert client.post("/api/verify", json={"nrkb": "DK1234ABC"}).json()["decision"] == "REVIEW"
        assert client.post("/api/verify", json={"nrkb": "DK1234ABC", "confirmed": True}).json()["decision"] == "MATCH"
        assert client.post("/api/analyze", files={"file": ("bad.exe", b"bad")}).status_code == 415
        assert client.post("/api/analyze", files={"file": ("empty.jpg", b"")}).status_code == 422
        assert client.post("/api/analyze", files={"file": ("test.jpg", b"x")}, data={"sample_fps": "nan"}).status_code == 422
        assert client.get("/api/jobs/unknown").status_code == 404


def test_actual_attribute_optimizer_and_checkpoint_roundtrip(tmp_path):
    from argparse import Namespace
    from research.attributes import AttributeRecognizer
    from research.training import train
    rows = []
    for i in range(8):
        Image.new("RGB", (40, 40), (i * 25, 40, 80)).save(tmp_path / f"{i}.png")
        rows.append({"path": f"{i}.png", "group": str(i), "make": "a" if i % 2 else "b", "model": "x" if i % 2 else "y", "color": "white" if i % 2 else "black"})
    source = tmp_path / "source.jsonl"
    source.write_text("\n".join(json.dumps(row) for row in rows))
    rows = read_annotations(source, tmp_path)
    for i, row in enumerate(rows): row["split"] = "train" if i < 4 else "validation" if i < 6 else "test"
    manifest = tmp_path / "manifest.jsonl"
    manifest.write_text("\n".join(json.dumps(row) for row in rows))
    output = tmp_path / "run"
    train(Namespace(epochs=1, batch_size=2, output=output, manifest=manifest, data=tmp_path, seed=42, threads=2,
                    device="cpu", task="attributes", heads=["make", "model", "color"], from_scratch=True, learning_rate=0.001))
    result = AttributeRecognizer(output / "best.pt").predict(Image.new("RGB", (40, 40)))
    assert set(result) == {"make", "model", "color"}
    assert (output / "history.json").is_file()

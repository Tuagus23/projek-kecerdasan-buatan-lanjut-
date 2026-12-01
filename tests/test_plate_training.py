import json
from argparse import Namespace

from PIL import Image

from research.data import read_annotations
from research.training import load_plate_detector, train


def test_plate_detector_optimizer_validation_and_checkpoint(tmp_path):
    rows = []
    for index in range(4):
        Image.new("RGB", (64, 48), (index * 45, 80, 100)).save(tmp_path / f"{index}.png")
        rows.append({"path": f"{index}.png", "group": str(index), "plate_bbox": [15, 20, 50, 35]})
    manifest = tmp_path / "manifest.jsonl"
    manifest.write_text("\n".join(json.dumps(row) for row in rows))
    rows = read_annotations(manifest, tmp_path)
    for index, row in enumerate(rows): row["split"] = "train" if index < 2 else "validation" if index == 2 else "test"
    manifest.write_text("\n".join(json.dumps(row) for row in rows))
    output = tmp_path / "plate-run"
    train(Namespace(epochs=1, batch_size=2, output=output, manifest=manifest, data=tmp_path, seed=42, threads=2,
                    device="cpu", task="plate", heads=[], from_scratch=True, learning_rate=0.001))
    assert load_plate_detector(output / "best.pt").training is False
    assert (output / "history.json").is_file()

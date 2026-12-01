import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path

from PIL import Image


def safe_image(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"Gambar harus berada dalam direktori dataset: {relative}")
    return path


def read_annotations(path: Path, root: Path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        raise ValueError("Anotasi kosong.")
    for row in rows:
        if not isinstance(row.get("group"), str) or not row["group"].strip():
            raise ValueError("Setiap anotasi memerlukan group kamera/sesi/track/hari.")
        image = safe_image(root, row["path"])
        with Image.open(image) as source:
            width, height = source.size
            source.verify()
        with Image.open(image) as source:
            if source.getexif().get(274, 1) != 1:
                raise ValueError(f"Orientasi EXIF harus dinormalisasi sebelum anotasi: {row['path']}")
        for key in ("vehicle_bbox", "plate_bbox"):
            box = row.get(key)
            if box is not None and (len(box) != 4 or not (0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height)):
                raise ValueError(f"{key} harus berupa [x1,y1,x2,y2] dalam piksel gambar: {row['path']}")
        with image.open("rb") as stream:
            row["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    return rows


def split_annotations(rows, seed=42):
    # Hash-identical images and source groups are joined before assigning a split.
    parent = {row["group"]: row["group"] for row in rows}

    def find(group):
        while parent[group] != group:
            parent[group] = parent[parent[group]]
            group = parent[group]
        return group

    hashes = {}
    for row in rows:
        group = find(row["group"])
        if row["sha256"] in hashes:
            parent[group] = find(hashes[row["sha256"]])
        hashes[row["sha256"]] = row["group"]
    groups = defaultdict(list)
    for row in rows:
        groups[find(row["group"])].append(row)
    if len(groups) < 3:
        raise ValueError("Diperlukan paling sedikit tiga grup independen setelah penggabungan duplikat.")
    units = list(groups.values())
    random.Random(seed).shuffle(units)
    counts = {"train": 0, "validation": 0, "test": 0}
    targets = {"train": 0.7 * len(rows), "validation": 0.15 * len(rows), "test": 0.15 * len(rows)}
    for index, unit in enumerate(units):
        remaining = len(units) - index
        empty = [key for key, count in counts.items() if count == 0]
        split = empty[0] if remaining == len(empty) else max(counts, key=lambda key: targets[key] - counts[key])
        for row in unit:
            row["split"] = split
        counts[split] += len(unit)
    return rows


def validate_splits(rows):
    seen_groups, seen_hashes, seen_paths = {}, {}, {}
    for row in rows:
        split = row.get("split")
        if split not in ("train", "validation", "test", "external"):
            raise ValueError("Split tidak dikenali. Jalankan prepare terlebih dahulu.")
        for value, seen, label in ((row["group"], seen_groups, "grup"), (row["sha256"], seen_hashes, "hash"),
                                   (row["path"], seen_paths, "path")):
            if value in seen and seen[value] != split:
                raise ValueError(f"Kebocoran {label} lintas split: {value}")
            seen[value] = split


def load_manifest(path: Path, root: Path):
    persisted = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    actual = read_annotations(path, root)
    for before, after in zip(persisted, actual, strict=True):
        if before.get("sha256") != after["sha256"]:
            raise ValueError(f"Gambar berubah sejak manifest dibuat: {before['path']}")
    validate_splits(actual)
    return actual

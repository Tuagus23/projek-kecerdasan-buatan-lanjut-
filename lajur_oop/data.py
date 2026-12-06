"""Konfigurasi, pengunduhan, pemeriksaan gambar, dan pembagian dataset."""

import csv
import hashlib
import json
import os
import random
import re
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms

CLASSES = ("bus", "car", "motorbike")
SPLITS = ("train", "val", "test")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def file_hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def image_path(root, relative):
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Gambar harus berada di dalam dataset: {relative}")
    return path


def open_rgb(path):
    with Image.open(path) as source:
        return ImageOps.exif_transpose(source).convert("RGB")


def image_transform(training=False):
    operations = (
        [
            transforms.RandomResizedCrop(224, scale=(0.8, 1.0)),
            transforms.RandomHorizontalFlip(),
            transforms.RandomRotation(5),
        ]
        if training
        else [transforms.Resize(256), transforms.CenterCrop(224)]
    )
    return transforms.Compose(
        [
            *operations,
            transforms.ToTensor(),
            transforms.Normalize((0.485, 0.456, 0.406), (0.229, 0.224, 0.225)),
        ]
    )


@dataclass(frozen=True)
class ExperimentConfig:
    """Satu tempat untuk mengatur eksperimen; tidak menyimpan model atau gambar."""

    output: Path
    epochs: int = 20
    batch_size: int = 32
    patience: int = 5
    seed: int = 42
    device: str = "auto"
    tensorboard: bool = False

    def __post_init__(self):
        if min(self.epochs, self.batch_size, self.patience) < 1:
            raise ValueError("Epoch, batch size, dan patience harus positif.")
        if self.device not in ("auto", "cpu", "cuda"):
            raise ValueError("Device harus auto, cpu, atau cuda.")

    def setup(self):
        random.seed(self.seed)
        np.random.seed(self.seed)
        torch.manual_seed(self.seed)
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
        torch.use_deterministic_algorithms(True, warn_only=True)
        torch.backends.cudnn.benchmark = False
        torch.set_num_threads(min(4, os.cpu_count() or 1))
        device = self.device
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        if device == "cuda" and not torch.cuda.is_available():
            raise ValueError("GPU CUDA tidak tersedia. Pilih cpu atau auto.")
        Path(self.output).mkdir(parents=True, exist_ok=True)
        return torch.device(device)


class DriveDataset:
    """Mengunduh arsip lewat login resmi Google, lalu mengekstraknya dengan aman."""

    def __init__(self, file_id, sha256=None):
        self.file_id = file_id
        self.sha256 = sha256

    def download(self, destination):
        import google.auth
        from google.auth.transport.requests import AuthorizedSession
        from google.colab import auth

        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.is_file():
            if self.sha256 and file_hash(destination) != self.sha256:
                raise ValueError("Arsip lokal berbeda dari checksum dataset.")
            return destination
        auth.authenticate_user()
        credentials, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/drive.readonly"]
        )
        temporary = destination.with_suffix(".download")
        with (
            AuthorizedSession(credentials) as session,
            session.get(
                f"https://www.googleapis.com/drive/v3/files/{self.file_id}",
                params={"alt": "media", "supportsAllDrives": "true"},
                stream=True,
                timeout=180,
            ) as response,
        ):
            response.raise_for_status()
            with temporary.open("wb") as stream:
                for chunk in response.iter_content(8 * 1024 * 1024):
                    stream.write(chunk)
        if self.sha256 and file_hash(temporary) != self.sha256:
            temporary.unlink()
            raise ValueError("Checksum unduhan dataset tidak cocok.")
        temporary.replace(destination)
        return destination

    def extract(self, archive_path, destination):
        destination = Path(destination).resolve()
        destination.mkdir(parents=True, exist_ok=True)
        digest = file_hash(archive_path)
        if self.sha256 and digest != self.sha256:
            raise ValueError("Checksum arsip dataset tidak cocok.")
        marker = destination / ".dataset_sha256"
        if marker.exists() and marker.read_text() != digest:
            raise ValueError("Gunakan direktori kosong untuk arsip dataset berbeda.")
        if not marker.exists():
            with zipfile.ZipFile(archive_path) as archive:
                if sum(item.file_size for item in archive.infolist()) > 8_000_000_000:
                    raise ValueError("Ukuran hasil ekstraksi melebihi 8 GB.")
                for item in archive.infolist():
                    target = (destination / item.filename).resolve()
                    symlink = (item.external_attr >> 16) & 0o170000 == 0o120000
                    if not target.is_relative_to(destination) or symlink:
                        raise ValueError("Arsip berisi path atau symlink tidak aman.")
                archive.extractall(destination)
            marker.write_text(digest)
        candidates = [
            destination,
            *sorted(p for p in destination.iterdir() if p.is_dir()),
        ]
        for candidate in candidates:
            if all((candidate / name).is_dir() for name in CLASSES):
                return candidate
        raise ValueError("Folder bus, car, dan motorbike tidak ditemukan.")


def split_by_group(rows, seed, ratios=(0.8, 0.1, 0.1)):
    """Satu grup selalu utuh; grup yang berbagi hash gambar juga disatukan."""
    parent = {row["group"]: row["group"] for row in rows}

    def find(group):
        while parent[group] != group:
            parent[group] = parent[parent[group]]
            group = parent[group]
        return group

    seen = {}
    for row in rows:
        digest = row["sha256"]
        if digest in seen:
            parent[find(row["group"])] = find(seen[digest])
        seen[digest] = row["group"]
    units = defaultdict(list)
    for row in rows:
        units[find(row["group"])].append(dict(row))
    groups = list(units.values())
    if len(groups) < 3:
        raise ValueError("Perlu minimal tiga grup independen untuk train/val/test.")
    random.Random(seed).shuffle(groups)
    labels = sorted({row.get("label", "all") for row in rows})
    totals = {
        label: sum(row.get("label", "all") == label for row in rows) for label in labels
    }
    counts = {split: dict.fromkeys(labels, 0) for split in SPLITS}
    remaining_units = {
        label: sum(
            any(row.get("label", "all") == label for row in unit) for unit in groups
        )
        for label in labels
    }
    result = []
    for index, unit in enumerate(groups):
        empty = [split for split in SPLITS if sum(counts[split].values()) == 0]
        unit_labels = {row.get("label", "all") for row in unit}
        required = {
            split: sum(
                counts[split][label] == 0
                and remaining_units[label]
                <= sum(counts[name][label] == 0 for name in SPLITS)
                for label in unit_labels
            )
            for split in SPLITS
        }
        if len(groups) - index == len(empty):
            selected = empty[0]
        else:
            selected = max(
                SPLITS,
                key=lambda split: (
                    required[split],
                    sum(
                        totals[label] * ratios[SPLITS.index(split)]
                        - counts[split][label]
                        for label in unit_labels
                    ),
                ),
            )
        for row in unit:
            row["split"] = selected
            counts[selected][row.get("label", "all")] += 1
            result.append(row)
        for label in unit_labels:
            remaining_units[label] -= 1
    return result


class VehicleDataset(Dataset):
    """PyTorch meminta satu gambar; objek ini mengembalikan tensor, label, dan path."""

    def __init__(self, root, rows, training=False):
        self.root = Path(root)
        self.rows = rows
        self.transform = image_transform(training)

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        photo = open_rgb(image_path(self.root, row["path"]))
        return self.transform(photo), CLASSES.index(row["label"]), row["path"]


class DatasetManager:
    """Memeriksa dataset sekali, mengunci split, lalu menyediakan DataLoader."""

    def __init__(self, root, manifest, seed=42):
        self.root = Path(root).resolve()
        self.manifest = Path(manifest)
        self.seed = seed
        self.rows = []
        self.excluded = []

    def scan(self, groups_csv=None):
        groups = {}
        if groups_csv:
            with Path(groups_csv).open(encoding="utf-8", newline="") as stream:
                for row in csv.DictReader(stream):
                    if not row.get("path") or not row.get("group", "").strip():
                        raise ValueError(
                            "CSV grup harus memuat path,group yang terisi."
                        )
                    if row["path"] in groups:
                        raise ValueError(f"Path grup berulang: {row['path']}")
                    groups[row["path"]] = row["group"]
        rows, hashes = [], {}
        self.excluded.clear()
        for label in CLASSES:
            folder = self.root / label
            if not folder.is_dir():
                raise ValueError(f"Folder kelas belum ada: {folder}")
            for path in sorted(folder.rglob("*")):
                if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
                    continue
                relative = path.relative_to(self.root).as_posix()
                if re.match(r"aug_\d+_", path.name, re.IGNORECASE):
                    self.excluded.append(
                        {"path": relative, "reason": "augmentasi arsip"}
                    )
                    continue
                image_path(self.root, relative)
                try:
                    with Image.open(path) as source:
                        source.verify()
                    open_rgb(path).load()
                except (OSError, ValueError, SyntaxError):
                    self.excluded.append({"path": relative, "reason": "gambar korup"})
                    continue
                digest = file_hash(path)
                if digest in hashes and hashes[digest]["label"] != label:
                    raise ValueError(
                        f"Gambar identik memiliki label berbeda: {relative}"
                    )
                if groups_csv and relative not in groups:
                    raise ValueError(f"Grup sumber belum diisi: {relative}")
                row = {
                    "path": relative,
                    "label": label,
                    "sha256": digest,
                    "group": groups.get(relative, relative),
                }
                rows.append(row)
                hashes[digest] = row
        if not rows:
            raise ValueError("Tidak ada gambar valid dalam dataset.")
        return rows

    def prepare(self, groups_csv=None):
        scanned = self.scan(groups_csv)
        if self.manifest.exists():
            payload = json.loads(self.manifest.read_text(encoding="utf-8"))
            if payload.get("version") != 1 or payload["seed"] != self.seed:
                raise ValueError("Manifest berbeda. Gunakan folder hasil baru.")
            expected = {row["path"]: row for row in payload["source_rows"]}
            if expected != {row["path"]: row for row in scanned}:
                raise ValueError(
                    "Dataset/grup berubah sejak split dikunci. Buat eksperimen baru."
                )
            self.rows = payload["rows"]
            self.excluded = payload["excluded"]
            retained = {row["sha256"] for row in self.rows}
            if retained != {row["sha256"] for row in scanned}:
                raise ValueError("Manifest tidak mencakup seluruh gambar unik.")
            for row in self.rows:
                original = {key: value for key, value in row.items() if key != "split"}
                if expected.get(row["path"]) != original:
                    raise ValueError(
                        "Isi baris manifest tidak cocok dengan sumber gambar."
                    )
        else:
            assigned = split_by_group(scanned, self.seed)
            seen = set()
            self.rows = []
            for row in assigned:
                if row["sha256"] in seen:
                    self.excluded.append(
                        {"path": row["path"], "reason": "duplikat identik"}
                    )
                else:
                    seen.add(row["sha256"])
                    self.rows.append(row)
            self.validate()
            self.manifest.parent.mkdir(parents=True, exist_ok=True)
            self.manifest.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "seed": self.seed,
                        "source_rows": scanned,
                        "rows": self.rows,
                        "excluded": self.excluded,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        self.validate()
        self.fingerprint = file_hash(self.manifest)
        return self

    def validate(self):
        seen = {key: {} for key in ("group", "sha256", "path")}
        if len({row["sha256"] for row in self.rows}) != len(self.rows):
            raise ValueError("Manifest memuat duplikat gambar.")
        for row in self.rows:
            if row["split"] not in SPLITS or row["label"] not in CLASSES:
                raise ValueError("Label atau split manifest tidak dikenali.")
            for key, values in seen.items():
                previous = values.setdefault(row[key], row["split"])
                if previous != row["split"]:
                    raise ValueError(f"Kebocoran {key} lintas split: {row[key]}")
        for split in SPLITS:
            for label in CLASSES:
                if not any(
                    row["split"] == split and row["label"] == label for row in self.rows
                ):
                    raise ValueError(
                        f"Kelas {label} tidak ada di {split}; tambahkan grup independen."
                    )

    def loader(self, split, batch_size=32):
        if split not in SPLITS:
            raise ValueError("Split harus train, val, atau test.")
        rows = [row for row in self.rows if row["split"] == split]
        if not rows:
            raise ValueError(f"Split {split} kosong.")
        return DataLoader(
            VehicleDataset(self.root, rows, training=split == "train"),
            batch_size=batch_size,
            shuffle=split == "train",
            generator=torch.Generator().manual_seed(self.seed),
        )

    def summary(self):
        return [
            {
                "kelas": label,
                **{
                    split: sum(
                        row["label"] == label and row["split"] == split
                        for row in self.rows
                    )
                    for split in SPLITS
                },
            }
            for label in CLASSES
        ]

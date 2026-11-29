import csv
import hashlib
import logging
import random
import re
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile

from PIL import Image


CLASSES = ("bus", "car", "motorbike")
SPLITS = ("train", "val", "test")
FIELDS = ("path", "label", "split", "sha256", "group")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
LOGGER = logging.getLogger(__name__)


def _read_csv(path: Path, fields: tuple[str, ...]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if sorted(reader.fieldnames or []) != sorted(fields):
            raise ValueError(f"CSV {path} harus memiliki kolom {', '.join(fields)}.")
        rows = []
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Baris {reader.line_num} di CSV {path} tidak valid.")
            rows.append(row)
    return rows


def _source_path(data_dir: Path, relative_path: str) -> Path:
    relative = PurePosixPath(relative_path)
    if (
        relative.is_absolute()
        or len(relative.parts) < 2
        or relative.parts[0] not in CLASSES
        or relative.as_posix() != relative_path
        or ".." in relative.parts
        or "\\" in relative_path
        or ":" in relative_path
    ):
        raise ValueError(f"Lokasi gambar {relative_path!r} tidak valid.")
    resolved = data_dir.joinpath(*relative.parts).resolve()
    if not resolved.is_relative_to(data_dir):
        raise ValueError(f"Gambar {relative_path!r} mengarah ke luar folder data.")
    return resolved


def _read_groups(groups_csv: Path | None) -> dict[str, str]:
    if groups_csv is None:
        return {}
    groups = {}
    for row in _read_csv(groups_csv, ("path", "group")):
        path = row["path"].strip().replace("\\", "/")
        group = row["group"].strip()
        if not path or not group:
            raise ValueError(f"Setiap entri di {groups_csv} perlu mengisi path dan group.")
        if path in groups:
            raise ValueError(f"Lokasi gambar {path!r} ditulis lebih dari sekali di {groups_csv}.")
        groups[path] = group
    return groups


def _scan_images(
    data_dir: Path, groups: dict[str, str], *, exclude_generated: bool = False
) -> list[dict[str, str]]:
    paths = []
    for label in CLASSES:
        class_dir = data_dir / label
        if not class_dir.is_dir():
            raise ValueError(f"Folder kelas {class_dir} tidak ditemukan.")
        paths.extend(
            path.relative_to(data_dir).as_posix()
            for path in class_dir.rglob("*")
            if path.suffix.lower() in IMAGE_EXTENSIONS and path.is_file()
        )

    unknown_paths = sorted(groups.keys() - set(paths))
    if unknown_paths:
        raise ValueError(f"Gambar {unknown_paths[0]!r} dari CSV grup tidak ditemukan.")

    if exclude_generated:
        original_paths = [
            path for path in paths
            if not re.fullmatch(r"aug_[0-9]+_.+", PurePosixPath(path).name, flags=re.IGNORECASE)
        ]
        LOGGER.warning("Melewati %d file augmentasi dari notebook lama.", len(paths) - len(original_paths))
        paths = original_paths

    rows = []
    for relative_path in sorted(paths):
        try:
            source = _source_path(data_dir, relative_path)
            content = source.read_bytes()
            with Image.open(BytesIO(content)) as image:
                image.load()
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            LOGGER.warning("Gambar %s dilewati (%s)", relative_path, error)
            continue
        rows.append(
            {
                "path": relative_path,
                "label": PurePosixPath(relative_path).parts[0],
                "split": "",
                "sha256": hashlib.sha256(content).hexdigest(),
                "group": groups.get(relative_path, ""),
            }
        )
    return rows


def _deduplicate(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    by_hash = defaultdict(list)
    for row in rows:
        by_hash[row["sha256"]].append(row)

    parents = {}

    def group_root(group: str) -> str:
        root = group
        while root in parents:
            root = parents[root]
        while group in parents and parents[group] != root:
            parent = parents[group]
            parents[group] = root
            group = parent
        return root

    unique = []
    for copies in by_hash.values():
        representative = copies[0]
        groups = sorted({group_root(row["group"]) for row in copies if row["group"]})
        # An exact duplicate can connect two otherwise separate source groups.
        if groups:
            representative["group"] = groups[0]
            for group in groups[1:]:
                parents[group] = groups[0]
        if len({row["label"] for row in copies}) > 1:
            LOGGER.warning(
                "Duplikat dengan label berbeda dilewati (%s)",
                ", ".join(row["path"] for row in copies),
            )
            continue
        for duplicate in copies[1:]:
            LOGGER.warning("Duplikat %s dilewati (identik dengan %s)", duplicate["path"], representative["path"])
        unique.append(representative)

    for row in unique:
        row["group"] = group_root(row["group"])
    return unique


def _require_class_coverage(rows: list[dict[str, str]], splits: tuple[str, ...]) -> None:
    pairs = {(row["split"], row["label"]) for row in rows}
    missing = [f"{split}/{label}" for split in splits for label in CLASSES if (split, label) not in pairs]
    if missing:
        raise ValueError(f"Tidak ada gambar valid untuk {', '.join(missing)}.")


def _repair_group_coverage(
    clusters: list[list[dict[str, str]]], cluster_counts: list[Counter[str]]
) -> None:
    label_bits = {label: 1 << index for index, label in enumerate(CLASSES)}
    complete_mask = (1 << (len(CLASSES) * len(SPLITS))) - 1
    # A state records which split/class pairs are covered and the cheapest moves to get there.
    states: dict[int, tuple[int, tuple[tuple[int, str], ...]]] = {0: (0, ())}
    for index, (cluster, counts) in enumerate(zip(clusters, cluster_counts)):
        original = cluster[0]["split"]
        label_mask = sum(label_bits[label] for label in counts)
        next_states = {}
        for covered, (cost, moves) in states.items():
            for split_index, split in enumerate(SPLITS):
                new_mask = covered | (label_mask << (split_index * len(CLASSES)))
                changed = split != original
                new_cost = cost + len(cluster) if changed else cost
                if new_mask not in next_states or new_cost < next_states[new_mask][0]:
                    new_moves = moves + ((index, split),) if changed else moves
                    next_states[new_mask] = (new_cost, new_moves)
        states = next_states

    if complete_mask not in states:
        raise ValueError("Grup saat ini tidak bisa dipisah tanpa memecah grup atau membuat split kehilangan kelas.")
    _, moves = states[complete_mask]
    for index, split in moves:
        for row in clusters[index]:
            row["split"] = split


def _assign_splits(rows: list[dict[str, str]], seed: int) -> None:
    by_group = defaultdict(list)
    for row in rows:
        key = ("group", row["group"]) if row["group"] else ("image", row["path"])
        by_group[key].append(row)

    clusters = list(by_group.values())
    random.Random(seed).shuffle(clusters)
    clusters.sort(key=len, reverse=True)
    cluster_counts = [Counter(row["label"] for row in cluster) for cluster in clusters]
    remaining = Counter(label for counts in cluster_counts for label in counts)
    for label in CLASSES:
        if remaining[label] < len(SPLITS):
            raise ValueError(f"Kelas {label!r} perlu minimal {len(SPLITS)} gambar atau grup unik setelah deduplikasi.")

    totals = Counter(row["label"] for row in rows)
    targets = {split: Counter() for split in SPLITS}
    for label in CLASSES:
        held_out = max(1, round(totals[label] * 0.1))
        targets["val"][label] = held_out
        targets["test"][label] = held_out
        targets["train"][label] = totals[label] - 2 * held_out

    split_counts = {split: Counter() for split in SPLITS}
    for cluster, counts in zip(clusters, cluster_counts):
        remaining.subtract(counts.keys())

        def score(split: str) -> tuple[int, float]:
            coverage_risk = 0
            delta = 0.0
            for label, size in counts.items():
                uncovered = sum(split_counts[other][label] == 0 for other in SPLITS if other != split)
                coverage_risk += max(0, uncovered - remaining[label])
                gap = split_counts[split][label] - targets[split][label]
                delta += ((gap + size) ** 2 - gap**2) / totals[label]
            return coverage_risk, delta

        selected = min(SPLITS, key=score)
        split_counts[selected].update(counts)
        for row in cluster:
            row["split"] = selected

    if any(split_counts[split][label] == 0 for split in SPLITS for label in CLASSES):
        _repair_group_coverage(clusters, cluster_counts)


def _write_manifest(manifest_path: Path, rows: list[dict[str, str]]) -> bool:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = manifest_path.with_name(manifest_path.name + ".lock")
    try:
        with lock_path.open("x"):
            pass
    except FileExistsError as error:
        raise ValueError(f"Pembuatan manifest terkunci oleh {lock_path}.") from error

    temp_path = None
    try:
        if manifest_path.exists():
            return False
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=manifest_path.parent, delete=False
        ) as stream:
            temp_path = Path(stream.name)
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        temp_path.replace(manifest_path)
        return True
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        lock_path.unlink()


def prepare_manifest(
    data_dir: Path,
    manifest_path: Path,
    seed: int,
    groups_csv: Path | None = None,
    *,
    exclude_generated: bool = False,
) -> list[dict[str, str]]:
    data_dir = data_dir.resolve()
    rows = _deduplicate(_scan_images(data_dir, _read_groups(groups_csv), exclude_generated=exclude_generated))
    _assign_splits(rows, seed)
    if manifest_path.exists() or not _write_manifest(manifest_path, rows):
        existing = read_manifest(data_dir, manifest_path)
        if existing != rows:
            raise ValueError(f"Manifest {manifest_path} sudah dikunci. Pilih lokasi lain untuk split baru.")
    return rows


def read_manifest(data_dir: Path, manifest_path: Path) -> list[dict[str, str]]:
    data_dir = data_dir.resolve()
    rows = _read_csv(manifest_path, FIELDS)
    used_paths = set()
    used_hashes = set()
    group_splits = {}
    _require_class_coverage(rows, SPLITS)
    for row in rows:
        relative = row["path"]
        source = _source_path(data_dir, relative)
        relative_path = PurePosixPath(relative)
        if relative_path.suffix.lower() not in IMAGE_EXTENSIONS or row["label"] != relative_path.parts[0]:
            raise ValueError(f"Label atau ekstensi {relative!r} di manifest tidak valid.")
        if row["split"] not in SPLITS or not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]):
            raise ValueError(f"Split atau SHA-256 untuk {relative!r} di manifest tidak valid.")
        if relative in used_paths or row["sha256"] in used_hashes:
            raise ValueError(f"Lokasi atau isi gambar {relative!r} terduplikasi di manifest.")
        group = row["group"]
        if group and group_splits.setdefault(group, row["split"]) != row["split"]:
            raise ValueError(f"Grup {group!r} muncul di lebih dari satu split.")
        try:
            with source.open("rb") as stream:
                actual_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        except OSError as error:
            raise ValueError(f"Gambar {relative!r} dari manifest gagal dibaca.") from error
        if actual_hash != row["sha256"]:
            raise ValueError(f"Gambar {relative!r} berubah sejak manifest dibuat.")
        used_paths.add(relative)
        used_hashes.add(actual_hash)
    return rows


def read_external_data(data_dir: Path) -> list[dict[str, str]]:
    rows = _deduplicate(_scan_images(data_dir.resolve(), {}))
    for row in rows:
        row["split"] = "external"
    _require_class_coverage(rows, ("external",))
    return rows

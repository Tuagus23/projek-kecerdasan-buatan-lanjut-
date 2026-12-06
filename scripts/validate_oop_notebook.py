"""Jalankan seluruh notebook pada subset foto nyata; simpan bukti terpisah."""

import argparse
import hashlib
import json
import os
import random
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "dataset_balanced")
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--per-class", type=int, default=30)
    parser.add_argument(
        "--extras", action="store_true", help="Jalankan LIME dan ekspor ONNX juga."
    )
    args = parser.parse_args()
    if args.epochs < 1 or args.per_class < 3:
        parser.error("Epoch minimal 1 dan jumlah gambar per kelas minimal 3.")
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d_%H%M%S")
    validation = ROOT / "artifacts" / "oop_validation" / stamp
    validation.mkdir(parents=True, exist_ok=False)
    rng = random.Random(42)
    counts, seen = {}, set()
    for label in ("bus", "car", "motorbike"):
        candidates = sorted(
            path
            for path in (args.data / label).rglob("*")
            if path.is_file()
            and path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
            and not re.match(r"aug_\d+_", path.name, re.IGNORECASE)
        )
        rng.shuffle(candidates)
        target = validation / "dataset" / label
        target.mkdir(parents=True)
        selected = 0
        for path in candidates:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            shutil.copy2(path, target / f"{selected:04d}{path.suffix.lower()}")
            selected += 1
            if selected == args.per_class:
                break
        if selected != args.per_class:
            raise ValueError(f"Gambar unik kelas {label} tidak cukup.")
        counts[label] = selected
    source = ROOT / "Lajur_Riset_Lengkap_Colab.ipynb"
    notebook = nbformat.read(source, as_version=4)
    settings = next(
        cell
        for cell in notebook.cells
        if cell.cell_type == "code" and "#@title Pengaturan eksperimen" in cell.source
    )
    overrides = {
        "DATASET_FOLDER": str(validation / "dataset"),
        "EPOCHS": args.epochs,
        "BATCH_SIZE": 8,
        "JALANKAN_LIME": args.extras,
        "EKSPOR_ONNX": args.extras,
    }
    for name, value in overrides.items():
        settings.source = re.sub(
            rf"^{name} = .*?$",
            lambda match, replacement=f"{name} = {value!r}": replacement,
            settings.source,
            flags=re.MULTILINE,
        )
    notebook.cells.insert(
        0,
        nbformat.v4.new_markdown_cell(
            f"# Bukti validasi lokal\n\n{sum(counts.values())} foto nyata dari arsip proyek; "
            f"{args.epochs} epoch baru. Eksekusi ini memeriksa program dan bukan hasil akhir riset. "
            "Autentikasi Drive dan GPU Colab tidak dijalankan di komputer ini."
        ),
    )
    os.environ["LAJUR_OOP_WORKDIR"] = str(validation / "workspace")

    def progress(cell, cell_index, **kwargs):
        if cell.cell_type == "code":
            print(
                f"Sel {cell_index + 1}/{len(notebook.cells)}: {cell.source.splitlines()[0][:90]}",
                flush=True,
            )

    client = NotebookClient(
        notebook,
        timeout=900,
        kernel_name="python3",
        resources={"metadata": {"path": str(ROOT)}},
        on_cell_start=progress,
    )
    executed = validation / "executed.ipynb"
    try:
        client.execute()
    finally:
        nbformat.write(notebook, executed)
    nbformat.validate(notebook)
    result = {
        "notebook": str(executed),
        "dataset_counts": counts,
        "epochs": args.epochs,
        "extras": args.extras,
        "status": "passed",
        "context": "local CPU validation",
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "executed_sha256": hashlib.sha256(executed.read_bytes()).hexdigest(),
        "cells": len(notebook.cells),
        "error_outputs": sum(
            output.output_type == "error"
            for cell in notebook.cells
            for output in cell.get("outputs", [])
        ),
    }
    (validation / "validation.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()

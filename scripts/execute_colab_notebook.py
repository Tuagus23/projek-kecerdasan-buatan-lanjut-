"""Execute the Drive-ready notebook locally and retain real outputs and provenance."""

import hashlib
import json
import os
from pathlib import Path
from datetime import datetime, timedelta, timezone

import nbformat
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parents[1]


def main():
    source = ROOT / "Lajur_Riset_Lengkap_Colab.ipynb"
    run = (
        ROOT
        / "artifacts"
        / "colab_validation"
        / datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d_%H%M%S_oop")
    )
    run.mkdir(parents=True)
    os.environ["LAJUR_LOCAL_PROJECT_ROOT"] = str(ROOT)
    os.environ["LAJUR_NOTEBOOK_WORKDIR"] = str(run)
    notebook = nbformat.read(source, as_version=4)

    def progress(cell, cell_index, **kwargs):
        if cell.cell_type == "code":
            print(
                f"Executing {cell_index + 1}/{len(notebook.cells)}: {cell.source.splitlines()[0][:100]}",
                flush=True,
            )

    client = NotebookClient(
        notebook,
        timeout=900,
        kernel_name="python3",
        resources={"metadata": {"path": str(ROOT)}},
        on_cell_start=progress,
    )
    try:
        client.execute()
    except Exception:
        nbformat.write(notebook, run / "failed.ipynb")
        raise
    nbformat.validate(notebook)
    nbformat.write(notebook, source)
    images = sum(
        "image/png" in output.get("data", {})
        for cell in notebook.cells
        for output in cell.get("outputs", [])
    )
    result = {
        "notebook": str(source),
        "workspace": str(run),
        "cells": len(notebook.cells),
        "images": images,
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "context": "local CPU validation; not Colab GPU training",
        "status": "executed locally; awaiting Drive update",
    }
    (ROOT / "artifacts" / "colab_validation" / "notebook_validation.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()

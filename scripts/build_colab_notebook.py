"""Entry point lama yang sekarang membangun notebook OOP mandiri."""

import argparse
from pathlib import Path

if __package__:
    from .build_oop_notebook import ROOT, build
else:
    from build_oop_notebook import ROOT, build


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", type=Path, default=ROOT / "Lajur_Riset_Lengkap_Colab.ipynb"
    )
    build(parser.parse_args().output)

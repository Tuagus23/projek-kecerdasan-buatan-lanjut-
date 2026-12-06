"""Bangun notebook Colab OOP mandiri tanpa bundle kode eksternal."""

if __package__:
    from .build_oop_notebook import ROOT, build
else:
    from build_oop_notebook import ROOT, build


if __name__ == "__main__":
    build(ROOT / "Lajur_Riset_Lengkap_Colab.ipynb")

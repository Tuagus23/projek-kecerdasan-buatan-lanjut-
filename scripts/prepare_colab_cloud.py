"""Build the small Drive-backed notebook; kept as a compatible entry point."""

from build_colab_notebook import ROOT, build

if __name__ == "__main__":
    build(ROOT / "Lajur_Riset_Lengkap_Colab.ipynb")

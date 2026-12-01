import os
import pickle
from collections import Counter
from pathlib import Path
from typing import BinaryIO

import streamlit as st
import torch
from PIL import Image, ImageOps

from vehicle_detection import MIN_DETECTION_SCORE, build_detector, detect_vehicles, draw_detections
from vehicle_model import CLASSES, inference_transform, load_checkpoint


PROJECT_DIR = Path(__file__).resolve().parent
CHECKPOINT_PATHS = {
    "MobileNetV3 Small": Path("artifacts/mobilenet_v3_small.pt"),
    "CNN": Path("artifacts/cnn.pt"),
    "MobileNetV3 Small (arsip Drive)": Path("artifacts/balanced_archive/mobilenet_v3_small.pt"),
    "CNN (arsip Drive)": Path("artifacts/balanced_archive/cnn.pt"),
    "CNN lama (checkpoint asli)": Path("data/legacy/model_best.pth"),
    "MobileNetV3 Small (sampel Drive)": Path("artifacts/drive_subset/mobilenet_v3_small.pt"),
    "CNN (sampel Drive)": Path("artifacts/drive_subset/cnn.pt"),
}
CLASS_LABELS = {"bus": "Bus", "car": "Mobil", "motorbike": "Motor", "truck": "Truk"}
MAX_UPLOAD_MB = 10
MAX_IMAGE_PIXELS = 32_000_000
DETECT_MODE = "Deteksi kendaraan"
CLASSIFY_MODE = "Klasifikasi satu kendaraan"


def available_checkpoints() -> dict[str, Path]:
    configured_path = os.environ.get("VEHICLE_CHECKPOINT")
    if configured_path:
        return {"Checkpoint pilihan": Path(configured_path).expanduser()}

    candidates = {
        label: PROJECT_DIR / relative_path
        for label, relative_path in CHECKPOINT_PATHS.items()
    }
    return {label: path for label, path in candidates.items() if path.is_file()}


@st.cache_resource(max_entries=2, show_spinner=False)
def load_model(checkpoint_path: str, modified_ns: int):
    # The modification time invalidates the cache when training replaces a checkpoint.
    model, metadata = load_checkpoint(Path(checkpoint_path), device="cpu")
    return model, inference_transform(metadata["architecture"]), metadata.get("legacy", False)


@st.cache_resource(show_spinner=False)
def load_detector() -> torch.nn.Module:
    return build_detector()


def read_photo(upload: BinaryIO) -> Image.Image:
    with Image.open(upload) as image:
        if image.format not in {"JPEG", "PNG", "WEBP"}:
            raise ValueError("Pilih foto JPEG, PNG, atau WebP.")
        if image.width * image.height > MAX_IMAGE_PIXELS:
            raise ValueError("Resolusi foto melebihi 32 megapiksel. Perkecil foto lalu unggah lagi.")
        if getattr(image, "is_animated", False):
            raise ValueError("Pilih foto tunggal. File ini berisi animasi.")
        return ImageOps.exif_transpose(image).convert("RGB")


def select_checkpoint() -> Path | None:
    checkpoints = available_checkpoints()
    if not checkpoints:
        st.info(
            "Belum ada checkpoint model. Ikuti langkah pelatihan di `README.md`, "
            "atau atur `VEHICLE_CHECKPOINT` "
            "ke lokasi checkpoint hasil pelatihan."
        )
        return None

    selection = (
        st.selectbox("Model", list(checkpoints))
        if len(checkpoints) > 1
        else next(iter(checkpoints))
    )
    checkpoint = checkpoints[selection]
    if checkpoint.parent == PROJECT_DIR / "artifacts/drive_subset":
        st.caption("Model ini dilatih pada sampel kecil dari dataset Drive.")
    if not checkpoint.is_file():
        st.error(
            "File di `VEHICLE_CHECKPOINT` tidak ditemukan. "
            "Periksa jalurnya, lalu jalankan ulang demo."
        )
        return None
    return checkpoint


def show_classification(photo: Image.Image, checkpoint: Path) -> None:
    try:
        with st.spinner("Memproses foto…"):
            model, transform, legacy = load_model(
                str(checkpoint.resolve()), checkpoint.stat().st_mtime_ns
            )
            with torch.inference_mode():
                scores = model(transform(photo).unsqueeze(0)).softmax(dim=1)[0]
                if not torch.isfinite(scores).all():
                    raise RuntimeError("Invalid model scores")
    except (OSError, RuntimeError, ValueError, pickle.UnpicklingError, EOFError):
        st.error(
            "Prediksi gagal. Periksa checkpoint yang dipilih atau latih kembali "
            "model sesuai petunjuk di `README.md`."
        )
        return

    ranked = sorted(
        zip(CLASSES, scores.tolist(), strict=True),
        key=lambda item: item[1],
        reverse=True,
    )
    st.metric("Prediksi", CLASS_LABELS[ranked[0][0]])
    st.table(
        [
            {"Kelas": CLASS_LABELS[label], "Skor model": f"{score:.1%}".replace(".", ",")}
            for label, score in ranked
        ],
        hide_index=True,
    )
    st.caption("Skor softmax menunjukkan pilihan relatif model di antara tiga kelas.")
    if legacy:
        st.caption("Prediksi ini memakai bobot CNN dari proyek lama.")

    photo.thumbnail((640, 420))
    st.image(photo, caption="Foto yang diunggah", alt="Foto kendaraan yang diunggah")


def show_detection(photo: Image.Image) -> None:
    try:
        with st.spinner("Mendeteksi kendaraan…"):
            detections = detect_vehicles(load_detector(), photo)
    except (OSError, RuntimeError, ValueError, pickle.UnpicklingError, EOFError):
        st.error("Deteksi gagal dijalankan. Bobot model perlu diunduh saat deteksi pertama. Periksa koneksi lalu coba lagi.")
        return

    if not detections:
        st.info(f"Tidak ada bus, mobil, motor, atau truk dengan skor deteksi minimal {MIN_DETECTION_SCORE:.0%}.")
        photo.thumbnail((900, 640))
        st.image(photo, alt="Foto kendaraan yang diunggah")
        return

    counts = Counter(detection.label for detection in detections)
    summary = " · ".join(f"{count} {CLASS_LABELS[label].lower()}" for label, count in counts.items())
    st.subheader(summary)
    st.image(draw_detections(photo, detections, CLASS_LABELS), alt=f"Foto dengan kotak deteksi untuk {summary}")
    st.table(
        [
            {
                "Kendaraan": f"{number}. {CLASS_LABELS[detection.label]}",
                "Skor deteksi": f"{detection.score:.1%}".replace(".", ","),
            }
            for number, detection in enumerate(detections, 1)
        ],
        hide_index=True,
    )


def run() -> None:
    st.set_page_config(page_title="Klasifikasi kendaraan")
    st.title("Klasifikasi kendaraan")
    mode = st.radio(
        "Cara analisis foto",
        (DETECT_MODE, CLASSIFY_MODE),
        index=1 if os.environ.get("VEHICLE_CHECKPOINT") else 0,
        key="analysis_mode",
    )

    checkpoint = None
    if mode == CLASSIFY_MODE:
        st.caption("Gunakan foto atau potongan yang berfokus pada satu kendaraan.")
        checkpoint = select_checkpoint()
        if checkpoint is None:
            return

    upload = st.file_uploader(
        "Foto kendaraan",
        type=["jpg", "jpeg", "png", "webp"],
        max_upload_size=MAX_UPLOAD_MB,
        key="photo",
    )
    if upload is None:
        return

    try:
        photo = read_photo(upload)
    except ValueError as error:
        st.error(str(error))
        return
    except (OSError, Image.DecompressionBombError):
        st.error("Foto gagal dibuka. Pilih file yang bisa dibuka sebagai JPEG, PNG, atau WebP.")
        return

    if checkpoint is None:
        show_detection(photo)
    else:
        show_classification(photo, checkpoint)


if __name__ == "__main__":
    run()

import argparse
import hashlib
import io
import json
import textwrap
import zipfile
from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]


def build(destination):
    files = [
        *ROOT.glob("*.py"),
        *ROOT.glob("requirements*.txt"),
        ROOT / "pytest.ini",
        ROOT / "README.md",
        ROOT / "RESEARCH.md",
        *ROOT.glob("research/*.py"),
        *ROOT.glob("tests/*.py"),
        *ROOT.glob("artifacts/balanced_archive/*.pt"),
        *ROOT.glob("artifacts/balanced_archive/*.csv"),
        *ROOT.glob("artifacts/balanced_archive/*history.json"),
        *ROOT.glob("artifacts/balanced_archive/evaluation/*"),
        ROOT / "web/public/media/jalan-jakarta.webp",
    ]
    files = sorted({path for path in files if path.is_file()})
    provenance = {
        "created": "2026-11-30",
        "dataset_file_id": "1cFmzYLvwNKXKDHCn355QXIp2YV32vukK",
        "dataset_sha256": "05deb1ae7701eb82181c5498375b4e14ad54ffe2b5ad1aa5fbe251f6d132d782",
        "files": {
            path.relative_to(ROOT).as_posix(): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in files
        },
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(
        buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for path in files:
            archive.writestr(path.relative_to(ROOT).as_posix(), path.read_bytes())
        archive.writestr("bundle_manifest.json", json.dumps(provenance, indent=2))
    payload = buffer.getvalue()
    (ROOT / "Lajur_Colab_Kode_dan_Checkpoint.zip").write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    cells = []

    def md(source):
        cells.append(nbf.v4.new_markdown_cell(textwrap.dedent(source).strip()))

    def code(source, *, form=False):
        cell = nbf.v4.new_code_cell(textwrap.dedent(source).strip())
        if form:
            cell.metadata["cellView"] = "form"
        cells.append(cell)

    md("""
    # Lajur: seluruh proses riset kendaraan dan TNKB Bali

    Notebook ini memperlihatkan data, pembersihan, preprocessing, arsitektur, pelatihan, evaluasi, deteksi, OCR, pelacakan video, dan pencocokan administrasi sintetis.

    **Cara membaca:** keluaran tersimpan pada notebook merupakan eksekusi validasi di komputer lokal. Secara bawaan, klasifikasi menggunakan checkpoint eksperimen arsip CPU satu epoch. Aktifkan **LATIH_ULANG** untuk melakukan pelatihan baru pada runtime Colab. Perangkat keras, waktu, serta hasil baru akan dicetak dari runtime yang benar-benar menjalankannya.

    **Batas data:** dataset lokal memiliki kelas bus/mobil/motor. Deteksi truk berasal dari bobot COCO. Model TNKB khusus serta merek/model/warna belum dilatih pada data Bali. Contoh OCR/video dan rekaman administrasi buatan selalu diberi label sintetis.

    Kode dan checkpoint dimuat dari berkas pendukung Drive yang diverifikasi SHA-256. Semua keluaran tersimpan berasal dari validasi lokal; pelatihan GPU Colab belum dijalankan pada versi arsip.

    ## Urutan proses

    1. Konfigurasi, runtime, dan sumber data.
    2. Memuat dataset dan memeriksa jumlah gambar.
    3. Membersihkan data dan mengunci split.
    4. Menampilkan preprocessing dan arsitektur CNN/MobileNet.
    5. Pelatihan atau pemuatan checkpoint arsip.
    6. Grafik pelatihan, confusion matrix, ROC/PR, kalibrasi, CI, LIME, TensorBoard, dan Netron.
    7. Deteksi empat jenis kendaraan dari foto.
    8. OCR pelat dengan bukti crop dan evaluasi CER.
    9. Pelacakan video dan konsensus beberapa frame.
    10. Pencocokan administrasi sintetis dengan tahap tinjauan.
    11. Persiapan dan pelatihan dataset Bali, evaluasi eksternal, serta ekspor hasil.
    """)
    md("""
    ## 1. Konfigurasi

    Jalankan sel berurutan. Untuk pelatihan baru, pilih runtime GPU melalui pengaturan runtime Colab jika tersedia, lalu ubah **LATIH_ULANG**. Mode arsip membaca checkpoint yang benar-benar pernah dilatih, tanpa mengaku melakukan pelatihan baru.

    Pengunduhan dataset Drive memerlukan login Google yang memiliki akses ke [arsip dataset](https://drive.google.com/file/d/1cFmzYLvwNKXKDHCn355QXIp2YV32vukK/view). Runtime Colab meminta otorisasi melalui dialog resmi ketika sel unduhan dijalankan.
    """)
    code(
        """
    #@title Konfigurasi eksperimen
    import os
    import base64
    import sys
    import json
    import time
    import platform
    import subprocess
    from pathlib import Path
    from datetime import datetime, timedelta, timezone

    LATIH_ULANG = False #@param {type:"boolean"}
    EPOCHS = 20 #@param {type:"integer"}
    BATCH_SIZE = 32 #@param {type:"integer"}
    JALANKAN_LIME = True #@param {type:"boolean"}
    BUKA_TENSORBOARD = False #@param {type:"boolean"}
    BUKA_NETRON = False #@param {type:"boolean"}
    SEED = 42 #@param {type:"integer"}
    DATASET_DRIVE_ID = "1cFmzYLvwNKXKDHCn355QXIp2YV32vukK" #@param {type:"string"}
    DATASET_SHA256 = "05deb1ae7701eb82181c5498375b4e14ad54ffe2b5ad1aa5fbe251f6d132d782"
    DATASET_FOLDER_OVERRIDE = "" #@param {type:"string"}
    GROUPS_CSV_PATH = "" #@param {type:"string"}
    FOTO_UJI_PATH = "" #@param {type:"string"}
    VIDEO_UJI_PATH = "" #@param {type:"string"}
    BALI_DATASET_PATH = "" #@param {type:"string"}
    LATIH_ATRIBUT_BALI = False #@param {type:"boolean"}
    LATIH_PELAT_BALI = False #@param {type:"boolean"}
    BANDINGKAN_SINGLE_TASK = False #@param {type:"boolean"}
    EPOCHS_BALI = 10 #@param {type:"integer"}
    TEST_OCR_JSONL = "" #@param {type:"string"}
    EXTERNAL_DATASET_PATH = "" #@param {type:"string"}
    JALANKAN_UJI_OTOMATIS = False #@param {type:"boolean"}
    UNDUH_ZIP_HASIL = False #@param {type:"boolean"}

    if EPOCHS < 1 or BATCH_SIZE < 1 or EPOCHS_BALI < 1:
        raise ValueError("Epoch dan batch size harus positif.")
    LOCAL_PROJECT = os.environ.get("LAJUR_LOCAL_PROJECT_ROOT", "")
    IS_COLAB = "google.colab" in sys.modules or "COLAB_RELEASE_TAG" in os.environ
    WORK_ROOT = Path(os.environ.get("LAJUR_NOTEBOOK_WORKDIR", "/content/lajur_research" if IS_COLAB else "lajur_notebook_workspace")).resolve()
    WORK_ROOT.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    print("Mode klasifikasi:", "pelatihan baru" if LATIH_ULANG else "checkpoint arsip CPU, satu epoch")
    print("Konteks eksekusi:", "Google Colab" if IS_COLAB else "validasi lokal")
    print("Direktori kerja:", WORK_ROOT)
    """,
        form=True,
    )
    code("""
    if IS_COLAB:
        packages = ["easyocr==1.7.2", "pandas", "matplotlib", "onnx", "httpx", "fastapi", "python-multipart", "pytest", "uvicorn", "scikit-learn>=1.6,<2", "tensorboard>=2.19,<3", "netron>=8,<10", "lime==0.2.0.1"]
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *packages], check=True)
    import random
    import numpy as np
    import pandas as pd
    import matplotlib.pyplot as plt
    import torch
    import torchvision
    from PIL import Image, ImageDraw, ImageFont
    from IPython.display import display, Markdown, Code

    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    torch.set_num_threads(min(4, os.cpu_count() or 1))
    DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
    versions = {"python": platform.python_version(), "torch": torch.__version__, "torchvision": torchvision.__version__, "device": DEVICE}
    if torch.cuda.is_available():
        versions["gpu"] = torch.cuda.get_device_name(0)
    display(pd.DataFrame([versions]))
    if DEVICE == "cpu" and LATIH_ULANG:
        print("Pelatihan memakai CPU. Ubah runtime ke GPU jika ingin mempercepatnya.")
    """)
    md("""
    ## 2. Kode dan checkpoint proyek

    Sel berikut memuat kode dan checkpoint dari berkas pendukung Drive. SHA-256 diperiksa sebelum ekstraksi dan setiap berkas diverifikasi terhadap manifest. Login Google runtime diperlukan saat mengunduh ulang, dengan akses baca ke Drive proyek.
    """)
    code(
        f"""#@title Ekstrak kode dan checkpoint Lajur yang disertakan
import hashlib, io, zipfile
BUNDLE_DRIVE_ID = "17iyrWpZwcoiehtVRYIPzxlXsoGBesALH"
BUNDLE_SHA256 = {digest!r}
local_bundle = Path(LOCAL_PROJECT) / "Lajur_Colab_Kode_dan_Checkpoint.zip" if LOCAL_PROJECT else None
bundle_path = WORK_ROOT / "lajur_kode_dan_checkpoint.zip"
if local_bundle is not None and local_bundle.is_file():
    bundle_bytes = local_bundle.read_bytes()
elif bundle_path.is_file() and hashlib.sha256(bundle_path.read_bytes()).hexdigest() == BUNDLE_SHA256:
    bundle_bytes = bundle_path.read_bytes()
elif IS_COLAB:
    from google.colab import auth
    import google.auth
    from google.auth.transport.requests import AuthorizedSession
    auth.authenticate_user()
    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive.readonly"])
    session = AuthorizedSession(credentials)
    response = session.get(f"https://www.googleapis.com/drive/v3/files/{{BUNDLE_DRIVE_ID}}",
                           params={{"alt":"media", "supportsAllDrives":"true"}}, timeout=180)
    response.raise_for_status()
    bundle_bytes = response.content
    if hashlib.sha256(bundle_bytes).hexdigest() != BUNDLE_SHA256:
        raise ValueError("Checksum unduhan kode/checkpoint tidak cocok.")
    bundle_path.write_bytes(bundle_bytes)
else:
    raise FileNotFoundError("Jalankan melalui Colab atau isi LAJUR_LOCAL_PROJECT_ROOT.")
if hashlib.sha256(bundle_bytes).hexdigest() != BUNDLE_SHA256:
    raise ValueError("Checksum bundle tidak cocok.")
with zipfile.ZipFile(io.BytesIO(bundle_bytes)) as archive:
    for member in archive.infolist():
        target = (WORK_ROOT / member.filename).resolve()
        if not target.is_relative_to(WORK_ROOT) or member.file_size > 100_000_000:
            raise ValueError("Path atau ukuran anggota bundle tidak valid.")
    archive.extractall(WORK_ROOT)
bundle_manifest = json.loads((WORK_ROOT / "bundle_manifest.json").read_text())
for relative, expected in bundle_manifest["files"].items():
    if hashlib.sha256((WORK_ROOT / relative).read_bytes()).hexdigest() != expected:
        raise ValueError(f"Berkas bundle berubah: {{relative}}")
sys.path.insert(0, str(WORK_ROOT))
os.chdir(WORK_ROOT)
RUN_ID = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d_%H%M%S")
RUN_DIR = WORK_ROOT / "artifacts" / "colab_runs" / RUN_ID
RUN_DIR.mkdir(parents=True, exist_ok=False)
print("Bundle terverifikasi:", len(bundle_manifest["files"]), "berkas")
print("Hasil eksekusi ini:", RUN_DIR)
""",
        form=True,
    )
    code("""
    sources = pd.DataFrame([
        {"Sumber": "dataset_balanced", "Peran": "Klasifikasi bus/car/motorbike", "Status": "arsip Drive proyek; sumber publik asli belum terverifikasi"},
        {"Sumber": "COCO", "Peran": "Bobot awal SSDLite, termasuk truck", "Status": "bobot pralatih; dataset mentah tidak diunduh"},
        {"Sumber": "ImageNet", "Peran": "Bobot awal MobileNetV3 Small", "Status": "bobot pralatih; dataset mentah tidak diunduh"},
        {"Sumber": "EasyOCR CRAFT + CRNN", "Peran": "lokalisasi teks dan OCR", "Status": "bobot publik; belum fine-tuning TNKB Bali"},
        {"Sumber": "Fixture sintetis", "Peran": "uji alur OCR/video dan administrasi", "Status": "bukan benchmark lapangan"},
        {"Sumber": "INDO-ALPR / InaV-Dash / Bali", "Peran": "kandidat pengembangan", "Status": "belum digunakan pada hasil arsip ini"},
    ])
    display(sources)
    """)
    md("""
    ## 3. Memuat dataset asli dari Drive

    Arsip proyek memiliki tiga direktori kelas: `bus`, `car`, dan `motorbike`. Data diekstrak ke disk runtime, sehingga pelatihan tidak membaca ribuan file langsung dari Drive. Pengunduhan menggunakan autentikasi resmi Google dan tidak mengubah sharing dataset.
    """)
    code("""
    import shutil
    if DATASET_FOLDER_OVERRIDE:
        DATA_DIR = Path(DATASET_FOLDER_OVERRIDE).expanduser().resolve()
    elif LOCAL_PROJECT:
        DATA_DIR = Path(LOCAL_PROJECT).resolve() / "data" / "dataset_balanced"
    elif IS_COLAB:
        from google.colab import auth
        import google.auth
        from google.auth.transport.requests import AuthorizedSession
        auth.authenticate_user()
        credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive.readonly"])
        session = AuthorizedSession(credentials)
        archive_path = WORK_ROOT / "data" / "dataset_balanced.zip"
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        if not archive_path.exists():
            response = session.get(f"https://www.googleapis.com/drive/v3/files/{DATASET_DRIVE_ID}",
                                   params={"alt": "media", "supportsAllDrives": "true"}, stream=True, timeout=180)
            response.raise_for_status()
            temporary = archive_path.with_suffix(".download")
            downloaded = 0
            with temporary.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=8*1024*1024):
                    if chunk:
                        handle.write(chunk)
                        downloaded += len(chunk)
                        print(f"Diunduh {downloaded / 1024**2:.1f} MB", end="\\r")
            temporary.replace(archive_path)
        with archive_path.open("rb") as handle:
            actual = hashlib.file_digest(handle, "sha256").hexdigest()
        if DATASET_DRIVE_ID == bundle_manifest["dataset_file_id"] and actual != DATASET_SHA256:
            raise ValueError("Arsip dataset berbeda dari versi eksperimen. Gunakan direktori dan manifest eksperimen baru.")
        extraction = WORK_ROOT / "data" / "extracted"
        extraction.mkdir(parents=True, exist_ok=True)
        if not (extraction / ".complete").exists():
            with zipfile.ZipFile(archive_path) as archive:
                if sum(member.file_size for member in archive.infolist()) > 8_000_000_000:
                    raise ValueError("Ukuran ekstraksi dataset melebihi batas 8 GB.")
                for member in archive.infolist():
                    target = (extraction / member.filename).resolve()
                    if not target.is_relative_to(extraction.resolve()) or (member.external_attr >> 16) & 0o170000 == 0o120000:
                        raise ValueError("Arsip memuat path atau symlink yang tidak diizinkan.")
                archive.extractall(extraction)
            (extraction / ".complete").write_text(actual)
        roots = [extraction, *[path for path in extraction.iterdir() if path.is_dir()]]
        DATA_DIR = next((path for path in roots if all((path / name).is_dir() for name in ["bus", "car", "motorbike"])), None)
        if DATA_DIR is None:
            raise ValueError("Folder kelas tidak ditemukan dalam arsip.")
    else:
        raise ValueError("Isi DATASET_FOLDER_OVERRIDE atau jalankan notebook melalui Google Colab.")

    from vehicle_data import CLASSES, IMAGE_EXTENSIONS
    raw_counts = {label: sum(path.suffix.lower() in IMAGE_EXTENSIONS for path in (DATA_DIR / label).rglob("*") if path.is_file()) for label in CLASSES}
    display(pd.DataFrame({"kelas": raw_counts.keys(), "jumlah_awal": raw_counts.values()}))
    print("Total awal:", sum(raw_counts.values()))
    print("Direktori dataset:", DATA_DIR)
    """)
    code("""
    fig, axes = plt.subplots(3, 4, figsize=(12, 8))
    for row, label in enumerate(CLASSES):
        candidates = sorted(path for path in (DATA_DIR / label).iterdir() if path.suffix.lower() in IMAGE_EXTENSIONS and not path.name.startswith("aug_"))
        for axis, path in zip(axes[row], candidates[:4]):
            with Image.open(path) as image:
                axis.imshow(image.convert("RGB"))
            axis.set_title(f"{label}: {path.name}", fontsize=8)
            axis.axis("off")
    fig.suptitle("Contoh gambar nyata dari arsip proyek")
    fig.tight_layout()
    fig.savefig(RUN_DIR / "contoh_dataset.png", dpi=130)
    plt.show()
    """)
    md("""
    ## 4. Pembersihan data dan pembagian train/validation/test

    File turunan `aug_<nomor>_*` disaring **sebelum split**. Gambar dengan byte identik disaring menggunakan SHA-256. Augmentasi pelatihan selanjutnya hanya terjadi pada train loader. Manifest menjaga gambar dan pembagian data tetap sama.

    Jika foto berasal dari video/sesi yang sama, isi `GROUPS_CSV_PATH` dengan CSV `path,group`. Tanpa metadata grup, split arsip hanya mengendalikan duplikat byte, belum menjamin kendaraan/sesi yang sama tidak tersebar lintas split. Untuk dataset Bali, gunakan protokol grup yang lebih ketat pada bagian 12.
    """)
    code("""
    from vehicle_data import prepare_manifest, read_manifest
    reference_manifest = WORK_ROOT / "artifacts" / "balanced_archive" / "manifest.csv"
    MANIFEST = RUN_DIR / "manifest.csv" if LATIH_ULANG else reference_manifest
    groups = Path(GROUPS_CSV_PATH).resolve() if GROUPS_CSV_PATH else None
    if groups is not None and not LATIH_ULANG:
        raise ValueError("Grup baru memerlukan LATIH_ULANG=True supaya checkpoint tidak dibandingkan pada split yang berbeda.")
    rows = prepare_manifest(DATA_DIR, MANIFEST, SEED, groups, exclude_generated=True)
    manifest_df = pd.DataFrame(rows)
    split_counts = pd.crosstab(manifest_df["label"], manifest_df["split"]).reindex(columns=["train", "val", "test"])
    display(split_counts)
    print("Total sesudah penyaringan:", len(rows))
    print("Dikeluarkan dari arsip awal:", sum(raw_counts.values()) - len(rows))
    print("Manifest SHA-256:", hashlib.sha256(MANIFEST.read_bytes()).hexdigest())
    manifest_df.to_csv(RUN_DIR / "manifest_terpakai.csv", index=False)
    """)
    md("""
    ## 5. Preprocessing, augmentasi, dan arsitektur model

    Kedua model menggunakan manifest yang sama. CNN dilatih dari awal. MobileNetV3 Small menggunakan bobot awal ImageNet dan head tiga kelas. Berikut transform, bentuk tensor, jumlah parameter, dan kode model yang benar-benar dipakai.
    """)
    code("""
    import inspect
    from vehicle_model import VehicleClassifierCNN, build_model, training_transform, inference_transform, load_rgb, load_checkpoint
    for name in ["cnn", "mobilenet_v3_small"]:
        print(name, "train:", training_transform(name))
        print(name, "inference:", inference_transform(name))
        model = build_model(name, pretrained=False)
        print("Parameter:", f"{sum(value.numel() for value in model.parameters()):,}")
        sample = inference_transform(name)(load_rgb(DATA_DIR / rows[0]["path"]))
        print("Bentuk satu input:", tuple(sample.shape))
        del model
    display(Code(inspect.getsource(VehicleClassifierCNN), language="python"))
    display(Code(inspect.getsource(build_model), language="python"))
    """)
    from colab_diagnostics import add_diagnostics_cells

    add_diagnostics_cells(md, code)
    md("""
    ## 8. Deteksi empat jenis kendaraan

    Detektor SSDLite menggunakan bobot COCO. Klasifikasi tiga kelas pada bagian sebelumnya merupakan tugas berbeda. Foto contoh Jakarta hanya mendemonstrasikan deteksi dan bukan benchmark Bali. Kredit: Nugroho Adie, [Wikimedia Commons, CC BY 2.0](https://commons.wikimedia.org/wiki/File:Traffic_in_the_street_of_Casablanca,_Jakarta;_November_2011.jpg).
    """)
    code("""
    from vehicle_detection import build_detector, detect_vehicles, draw_detections
    LABELS = {"bus": "Bus", "car": "Mobil", "motorbike": "Motor", "truck": "Truk", "unknown": "Belum teridentifikasi"}
    sample_photo = Path(FOTO_UJI_PATH) if FOTO_UJI_PATH else WORK_ROOT / "web/public/media/jalan-jakarta.webp"
    road_photo = load_rgb(sample_photo)
    detector = build_detector()
    detections = detect_vehicles(detector, road_photo)
    display(pd.DataFrame([{"kelas": item.label, "skor": item.score, "bbox_piksel": item.box} for item in detections]))
    annotated = draw_detections(road_photo, detections, LABELS)
    display(annotated)
    annotated.save(RUN_DIR / "deteksi_kendaraan.png")
    print("Bobot: SSDLite320 MobileNetV3 Large COCO V1. Bukan model yang dilatih pada dataset tiga kelas tadi.")
    del detector
    """)
    md("""
    ## 9. OCR NRKB: gambar masukan, kandidat, skor, dan bukti

    Contoh berikut **sintetis**: teks `DK 1234 ABC` dibuat untuk memeriksa fungsi program. CRAFT mendeteksi teks umum dan CRNN mengenali karakter. Tanpa model khusus TNKB, skor detektor pelat belum tersedia, sehingga pencocokan otomatis ditahan untuk tinjauan manusia.
    """)
    code("""
    from research.pipeline import ResearchPipeline
    from research.metrics import ocr_metrics
    synthetic_photo = Image.new("RGB", (640, 200), "white")
    font_path = next((path for path in [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")] if path.is_file()), None)
    font = ImageFont.truetype(str(font_path), 70) if font_path else ImageFont.load_default(size=64)
    ImageDraw.Draw(synthetic_photo).text((25, 45), "DK 1234 ABC", font=font, fill="black")
    synthetic_photo.save(RUN_DIR / "sintetis_pelat.png")
    display(Markdown("**Masukan sintetis, bukan foto kendaraan lapangan:**"))
    display(synthetic_photo)
    pipeline = ResearchPipeline()
    pipeline.load(print)
    plate = pipeline.read_plate(synthetic_photo)
    predicted_plate = plate["nrkb"] if plate else ""
    display(pd.DataFrame([{"ground_truth": "DK1234ABC", "prediksi": predicted_plate,
                           "confidence": plate["confidence"] if plate else None,
                           "metode": plate["method"] if plate else "tidak terbaca"}]))
    synthetic_ocr_metrics = ocr_metrics([{"plate_text": "DK1234ABC", "prediction": predicted_plate}])
    print("Metrik SATU contoh sintetis:", synthetic_ocr_metrics)
    if plate:
        from IPython.display import Image as DisplayImage
        display(DisplayImage(data=base64.b64decode(plate["evidence"].split(",", 1)[1])))
    (RUN_DIR / "ocr_sintetis.json").write_text(json.dumps({"plate": plate, "metrics": synthetic_ocr_metrics}, indent=2))
    if FOTO_UJI_PATH:
        real_photo_result = pipeline.image(road_photo, print)
        display(pd.DataFrame([{"kelas": obj["label"], "nrkb": obj["plate"]["nrkb"] if obj.get("plate") else None,
                               "skor_ocr": obj["plate"]["confidence"] if obj.get("plate") else None,
                               "keputusan": obj["verification"]["decision"]} for obj in real_photo_result["objects"]]))
        (RUN_DIR / "hasil_foto_pengguna.json").write_text(json.dumps(real_photo_result, indent=2))
    """)
    md("""
    ## 10. Video: sampling, ID track, dan konsensus

    Video sintetis tiga detik dibuat dari gambar teks tadi. Ini menguji sampling dan voting, bukan akurasi tracking kendaraan bergerak. Tracker yang digunakan adalah **IoU + Hungarian baseline**, bukan ByteTrack. Pada video nyata, oklusi dan perpindahan kendaraan dapat menyebabkan ID berganti.
    """)
    code("""
    import cv2
    fixture_video = RUN_DIR / "sintetis_video.mp4"
    writer = cv2.VideoWriter(str(fixture_video), cv2.VideoWriter_fourcc(*"mp4v"), 3, synthetic_photo.size)
    if not writer.isOpened():
        raise RuntimeError("Encoder video uji tidak tersedia.")
    for _ in range(9):
        writer.write(cv2.cvtColor(np.array(synthetic_photo), cv2.COLOR_RGB2BGR))
    writer.release()
    synthetic_video_result = pipeline.video(fixture_video, sample_fps=1, progress=print,
                                             on_frame=lambda item: print(json.dumps(item), flush=True))
    frame_rows = []
    for frame in synthetic_video_result["frames"]:
        for obj in frame["objects"]:
            frame_rows.append({"detik": frame["timestamp"], "track_id": obj["track_id"],
                               "ocr": obj["plate"]["nrkb"] if obj.get("plate") else "",
                               "jumlah_bacaan_sampai_frame": obj.get("consensus", {}).get("count", 0)})
    display(pd.DataFrame(frame_rows))
    print("Konsensus AKHIR per track:")
    display(pd.json_normalize(synthetic_video_result["tracks"]))
    fig, axes = plt.subplots(1, len(synthetic_video_result["frames"]), figsize=(12, 3), squeeze=False)
    for axis, frame in zip(axes[0], synthetic_video_result["frames"]):
        axis.imshow(synthetic_photo)
        axis.set_title(f"SINTETIS: t={frame['timestamp']:.1f}s\\n{len(frame['objects'])} temuan")
        axis.axis("off")
    fig.tight_layout()
    fig.savefig(RUN_DIR / "frame_video_sintetis.png", dpi=130)
    plt.show()
    (RUN_DIR / "hasil_video_sintetis.json").write_text(json.dumps(synthetic_video_result, indent=2))
    if VIDEO_UJI_PATH:
        real_video_result = pipeline.video(Path(VIDEO_UJI_PATH), sample_fps=1, progress=print,
                                           on_frame=lambda item: print(json.dumps(item), flush=True))
        display(pd.json_normalize(real_video_result["tracks"]))
        (RUN_DIR / "hasil_video_pengguna.json").write_text(json.dumps(real_video_result, indent=2))
    else:
        print("Video lapangan belum dipilih. Isi VIDEO_UJI_PATH untuk analisis video asli, maksimal120 detik.")
    """)
    md("""
    ## 11. Pencocokan administrasi sintetis dan tinjauan

    OCR menghasilkan kandidat identitas, bukan bukti pajak aktif. Contoh rekaman berikut sepenuhnya buatan dan tidak memuat identitas pemilik. Status PKB, pengesahan tahunan, dan masa berlaku STNK dibedakan. Tidak ada koneksi pemerintah.
    """)
    code("""
    from research.verification import VerificationService, SYNTHETIC_RECORDS
    verification = VerificationService()
    display(pd.DataFrame.from_dict(SYNTHETIC_RECORDS, orient="index").rename_axis("nrkb"))
    pending = verification.verify("DK1234ABC", confidence=0.99, vehicle_confidence=0.99)
    print("Tanpa bukti skor detektor pelat:", pending["decision"], pending["reason"])
    output_rows = []
    for nrkb in SYNTHETIC_RECORDS:
        match = verification.verify(nrkb, confirmed=True)
        output_rows.append({"nrkb": nrkb, "source": match["source"], "decision": match["decision"], **match["record"]})
    display(pd.DataFrame(output_rows))
    mismatch = verification.verify("DK1234ABC", confirmed=True, observed={"vehicle_type": "truck"})
    no_match = verification.verify("DK9999QQQ", confirmed=True)
    display(pd.DataFrame([{"kasus": "atribut tidak sesuai", "decision": mismatch["decision"], "alasan": mismatch["reason"]},
                          {"kasus": "rekaman tidak ada", "decision": no_match["decision"], "alasan": no_match["reason"]}]))
    (RUN_DIR / "administrasi_sintetis.json").write_text(json.dumps(output_rows, indent=2))
    """)
    md("""
    ## 12. Dataset Bali: anotasi dan split berdasarkan grup

    Bagian ini siap dijalankan setelah dataset Bali tersedia. Satu baris JSONL mewakili satu kendaraan. Kotak menggunakan piksel asli `[x1,y1,x2,y2]`; beberapa kendaraan pada gambar sama menggunakan beberapa baris. `group` harus mengikat sumber yang tidak boleh bocor lintas split, misalnya sesi kamera/hari atau kendaraan yang sama.

    Contoh skema di bawah **bukan label lapangan**. Pipeline tidak mengarang label merek/model/warna untuk dataset tiga kelas yang sudah ada. Manifest riset menargetkan70/15/15 per grup; rasio aktual bergantung pada ukuran grup.
    """)
    code("""
    annotation_example = {"path": "images/frame_001.jpg", "group": "camera01_20261130_session01",
                          "vehicle_type": "car", "vehicle_bbox": [20, 30, 600, 450],
                          "make": "Toyota", "model": "Avanza", "color": "white",
                          "plate_bbox": [180, 320, 360, 380], "plate_text": "DK1234ABC", "quality_flags": ["day"]}
    print(json.dumps(annotation_example, indent=2))
    BALI_DIR = Path(BALI_DATASET_PATH).expanduser().resolve() if BALI_DATASET_PATH else WORK_ROOT / "data" / "bali"
    BALI_ANNOTATIONS = BALI_DIR / "annotations.jsonl"
    BALI_MANIFEST = RUN_DIR / "bali_manifest.jsonl"
    BALI_READY = BALI_ANNOTATIONS.is_file()
    if BALI_READY:
        run_command("-m", "research.training", "prepare", "--data", BALI_DIR, "--annotations", BALI_ANNOTATIONS, "--output", BALI_MANIFEST)
        bali_rows = [json.loads(line) for line in BALI_MANIFEST.read_text().splitlines() if line.strip()]
        display(pd.crosstab(pd.DataFrame(bali_rows)["vehicle_type"], pd.DataFrame(bali_rows)["split"]))
    else:
        print("BELUM TERSEDIA: dataset Bali beranotasi. Pelatihan khusus Bali di bawah dilewati.")
    """)
    md("""
    ### CNN multi-task dan pembanding single-task

    Model memiliki shared backbone MobileNetV3 Small dengan head make/model/color. Single-task memakai satu head. Setiap head memerlukan minimal dua kelas train serta label validation yang dikenal. Checkpoint dipilih dari macro-F1 validation; test dievaluasi terpisah.
    """)
    code("""
    from research.attributes import AttributeCNN
    display(Code(inspect.getsource(AttributeCNN), language="python"))
    ATTRIBUTE_RUN = RUN_DIR / "bali_multitask"
    if BALI_READY and LATIH_ATRIBUT_BALI:
        run_command("-m", "research.training", "train", "--task", "attributes", "--data", BALI_DIR,
                    "--manifest", BALI_MANIFEST, "--output", ATTRIBUTE_RUN, "--epochs", EPOCHS_BALI,
                    "--batch-size", 8, "--device", DEVICE, "--seed", SEED)
        run_command("-m", "research.training", "evaluate", "--data", BALI_DIR, "--manifest", BALI_MANIFEST,
                    "--checkpoint", ATTRIBUTE_RUN / "best.pt", "--output", ATTRIBUTE_RUN / "test.json")
        display(pd.read_json(ATTRIBUTE_RUN / "history.json"))
        print((ATTRIBUTE_RUN / "test.json").read_text())
        if BANDINGKAN_SINGLE_TASK:
            for head in ["make", "model", "color"]:
                target = RUN_DIR / f"bali_single_{head}"
                run_command("-m", "research.training", "train", "--task", "attributes", "--heads", head,
                            "--data", BALI_DIR, "--manifest", BALI_MANIFEST, "--output", target,
                            "--epochs", EPOCHS_BALI, "--batch-size", 8, "--device", DEVICE, "--seed", SEED)
                run_command("-m", "research.training", "evaluate", "--data", BALI_DIR, "--manifest", BALI_MANIFEST,
                            "--checkpoint", target / "best.pt", "--output", target / "test.json")
    else:
        print("Pelatihan atribut belum dijalankan. Isi dataset Bali dan aktifkan LATIH_ATRIBUT_BALI.")
    """)
    md("""
    ### Fine-tuning detektor pelat TNKB

    SSDLite320 dua kelas mengawali backbone/regresi box dari bobot COCO dan membuat head klasifikasi pelat baru. Evaluasi mengukur AP per kelas pada IoU0,5 sampai0,95 dengan interpolasi101 titik, bukan replikasi penuh protokol COCO. Recognizer OCR tetap memakai bobot publik EasyOCR; pelatihan recognizer belum diimplementasikan.
    """)
    code("""
    from research.training import build_plate_detector
    display(Code(inspect.getsource(build_plate_detector), language="python"))
    PLATE_RUN = RUN_DIR / "bali_plate"
    if BALI_READY and LATIH_PELAT_BALI:
        run_command("-m", "research.training", "train", "--task", "plate", "--data", BALI_DIR,
                    "--manifest", BALI_MANIFEST, "--output", PLATE_RUN, "--epochs", EPOCHS_BALI,
                    "--batch-size", 4, "--device", DEVICE, "--seed", SEED)
        run_command("-m", "research.training", "evaluate", "--data", BALI_DIR, "--manifest", BALI_MANIFEST,
                    "--checkpoint", PLATE_RUN / "best.pt", "--output", PLATE_RUN / "test.json")
        display(pd.read_json(PLATE_RUN / "history.json"))
        print((PLATE_RUN / "test.json").read_text())
    else:
        print("Pelatihan TNKB belum dijalankan. Isi bbox pelat dan aktifkan LATIH_PELAT_BALI.")
    """)
    md("""
    ## 13. Evaluasi OCR, kondisi sulit, konsensus, dan uji eksternal

    `TEST_OCR_JSONL` harus berisi hanya data evaluasi dengan `plate_text` ground truth. `quality_flags` menghasilkan laporan per kondisi. Untuk membandingkan single-frame dengan konsensus, tambahkan `session`, `track_id`, dan `confidence` ke pasangan prediksi. Evaluasi end-to-end memerlukan anotasi benar/salah pada setiap tahap, bukan hanya teks pelat.

    Set eksternal harus berasal dari grup dan hash gambar berbeda dari seluruh manifest pelatihan. Tanpa dataset dan ground truth ini, notebook tidak menampilkan angka performa lapangan.
    """)
    code("""
    if TEST_OCR_JSONL and BALI_READY:
        run_command("-m", "research.run", TEST_OCR_JSONL, "--kind", "ocr-batch", "--data", BALI_DIR,
                    "--output", RUN_DIR / "ocr_test.json")
        run_command("-m", "research.training", "ocr-metrics", "--predictions", RUN_DIR / "ocr_test.json",
                    "--output", RUN_DIR / "ocr_metrics.json")
        print((RUN_DIR / "ocr_metrics.json").read_text())
    else:
        print("Evaluasi OCR lapangan dilewati: isi TEST_OCR_JSONL dan direktori Bali.")
    if EXTERNAL_DATASET_PATH and (ATTRIBUTE_RUN / "best.pt").is_file():
        external_dir = Path(EXTERNAL_DATASET_PATH).expanduser().resolve()
        external_manifest = RUN_DIR / "external_manifest.jsonl"
        run_command("-m", "research.training", "prepare", "--data", external_dir,
                    "--annotations", external_dir / "annotations.jsonl", "--output", external_manifest, "--external")
        run_command("-m", "research.training", "evaluate", "--data", external_dir, "--manifest", external_manifest,
                    "--split", "external", "--training-manifest", BALI_MANIFEST,
                    "--checkpoint", ATTRIBUTE_RUN / "best.pt", "--output", RUN_DIR / "external_test.json")
        print((RUN_DIR / "external_test.json").read_text())
    else:
        print("Uji eksternal belum dijalankan: dataset eksternal atau checkpoint atribut belum tersedia.")
    """)
    md("""
    ## 14. Uji otomatis dan ekspor hasil

    Uji otomatis mencakup normalisasi NRKB, confidence gate, status administrasi, temporal voting, kebocoran grup/hash/path, CER/AP, kontrak API, serta satu epoch training dan pemuatan ulang checkpoint pada fixture sementara. Uji fixture bukan ukuran akurasi lapangan.
    """)
    code("""
    if JALANKAN_UJI_OTOMATIS:
        run_command("-m", "pytest", "-q")
    else:
        print("Uji otomatis opsional: aktifkan JALANKAN_UJI_OTOMATIS lalu jalankan sel ini lagi.")
    execution_summary = {"run_id": RUN_ID, "runtime": versions,
                         "execution_context": "colab" if IS_COLAB else "local validation",
                         "classification_mode": "fresh training" if LATIH_ULANG else "archived CPU checkpoints, one epoch",
                         "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
                         "dataset": str(DATA_DIR), "dataset_samples": len(rows),
                         "bali_annotations_available": BALI_READY,
                         "official_administration_connected": False,
                         "synthetic_checks_are_field_benchmark": False}
    (RUN_DIR / "ringkasan_eksekusi.json").write_text(json.dumps(execution_summary, indent=2))
    from research.artifacts import ExperimentArchive
    result_archive = ExperimentArchive(RUN_DIR)
    output_zip = result_archive.write()
    print("Arsip hasil:", output_zip.name, f"({output_zip.stat().st_size/1024**2:.2f} MB)")
    display(pd.DataFrame(result_archive.inventory()))
    if IS_COLAB and UNDUH_ZIP_HASIL:
        from google.colab import files
        files.download(str(output_zip))
    else:
        print("Di Colab, aktifkan UNDUH_ZIP_HASIL untuk mengunduh semua hasil sebelum runtime dihapus.")
    """)
    md("""
    ## Sumber dan batas interpretasi

    - Dataset gambar: arsip `dataset_balanced.zip` di Google Drive proyek. Sumber publik awal belum terverifikasi. Gambar arsip tidak diberi label merek/model/warna atau bbox TNKB.
    - [TorchVision SSDLite320](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html): bobot kendaraan COCO.
    - [TorchVision MobileNetV3 Small](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.mobilenet_v3_small.html): bobot awal ImageNet.
    - [EasyOCR](https://github.com/JaidedAI/EasyOCR): CRAFT dan recognizer CRNN publik.
    - [INDO-ALPR](https://data.mendeley.com/datasets/j3256db3fz/1) dan [studi InaV-Dash](https://doi.org/10.3390/jimaging8110293): referensi pengembangan, belum digunakan dalam eksperimen arsip.
    - [FAQ resmi Google Colab](https://research.google.com/colaboratory/faq.html): notebook, runtime, dan akses Google Drive.

    Akurasi klasifikasi arsip tidak mewakili akurasi deteksi, OCR, video, maupun administrasi. Hasil sintetis memeriksa alur program. Penelitian Bali memerlukan data beranotasi, split sumber, uji eksternal, kalibrasi ambang, dan pengukuran per kondisi.
    """)
    notebook = nbf.v4.new_notebook(
        cells=cells,
        metadata={
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3.11"},
            "colab": {"name": destination.name, "provenance": [], "toc_visible": True},
            "accelerator": "GPU",
            "lajur_bundle_drive_id": "17iyrWpZwcoiehtVRYIPzxlXsoGBesALH",
        },
    )
    for index, cell in enumerate(notebook.cells):
        cell["id"] = f"lajur-full-{index:03d}"
        if cell.cell_type == "code":
            compile(cell.source, f"notebook-cell-{index}", "exec")
    nbf.validate(notebook)
    destination.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(notebook, destination)
    print(
        json.dumps(
            {
                "notebook": str(destination),
                "cells": len(cells),
                "bytes": destination.stat().st_size,
                "bundle_bytes": len(payload),
                "bundle_sha256": digest,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", type=Path, default=ROOT / "Lajur_Riset_Lengkap_Colab.ipynb"
    )
    build(parser.parse_args().output)

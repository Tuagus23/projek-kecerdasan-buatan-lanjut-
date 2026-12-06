"""Bangun notebook mandiri dari class Python yang juga diuji secara lokal."""

import argparse
import ast
import json
import textwrap
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "lajur_oop"


def build(destination):
    cells = []

    def md(source):
        cells.append(nbformat.v4.new_markdown_cell(textwrap.dedent(source).strip()))

    def code(source, form=False):
        cell = nbformat.v4.new_code_cell(textwrap.dedent(source).strip())
        if form:
            cell.metadata["cellView"] = "form"
        cells.append(cell)

    def classes(filename, descriptions):
        source = (PACKAGE / filename).read_text(encoding="utf-8")
        tree = ast.parse(source)
        helpers = []
        definitions = []
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and node.level:
                continue
            if (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
            ):
                continue
            if isinstance(node, ast.ClassDef):
                definitions.append(node)
            else:
                helpers.append(ast.get_source_segment(source, node))
        if helpers:
            code("\n\n".join(helpers))
        for node in definitions:
            md(f"### `{node.name}`\n\n{descriptions[node.name]}")
            start = min(
                [node.lineno, *[decorator.lineno for decorator in node.decorator_list]]
            )
            code("\n".join(source.splitlines()[start - 1 : node.end_lineno]))

    md("""
    # Lajur — OOP dari awal

    Kode ini ditulis ulang dari awal. **Seluruh class ditampilkan langsung di notebook**;
    tidak ada ZIP kode, impor `research`, atau ketergantungan pada proyek lama.

    Tujuan: klasifikasi bus/mobil/motor, deteksi empat jenis kendaraan termasuk truk,
    OCR pelat, evaluasi foto, serta eksperimen atribut dan detektor pelat.

    **Mulai:** pilih runtime GPU jika tersedia, isi konfigurasi, lalu jalankan sel dari atas.
    Bawaan notebook melakukan training baru. Angka hasil baru muncul setelah kode dijalankan.
    Checkpoint lama tidak cocok dengan arsitektur CNN baru ini.

    | Objek | Tanggung jawab | Pemakaian utama |
    |---|---|---|
    | `ExperimentConfig` | Konfigurasi dan seed | `config.setup()` |
    | `DatasetManager` | Validasi, split, dan loader | `data.prepare()` |
    | `VehicleClassifier` | CNN atau MobileNet | `model.predict(photo)` |
    | `ClassifierTrainer` | Training dan checkpoint | `trainer.fit()` |
    | `ClassifierEvaluator` | Metrik dan visualisasi | `evaluator.evaluate(data)` |
    | `VehicleDetector`, `PlateReader` | Deteksi dan OCR | `predict()`, `read()` |
    | `VehicleAnalyzer` | Menggabungkan objek foto | `analyzer.image(photo)` |
    | `OCRBenchmark`, `DetectionBenchmark` | Evaluasi berlabel | `benchmark.evaluate(rows)` |
    | `AnnotationData`, `AttributeTrainer`, `PlateTrainer` | Riset Bali opsional | `prepare()`, `fit()` |

    `Dataset` dan `nn.Module` memakai inheritance bawaan PyTorch. Alur aplikasi memakai
    composition: objek yang kecil bekerja sama, dengan satu tugas utama per class.
    """)
    md("""
    ## 1. Instalasi dan konfigurasi

    Login Google hanya dipakai saat mengunduh dataset Drive. Jika dataset sudah ada,
    isi `DATASET_FOLDER`; direktori itu harus berisi `bus/`, `car/`, `motorbike/`.
    `GROUPS_CSV` opsional berisi `path,group`, untuk mengikat foto dari sumber/sesi yang sama.
    """)
    code("""
    import os
    import sys
    import subprocess
    import platform
    from pathlib import Path
    from datetime import datetime, timezone, timedelta

    IS_COLAB = "COLAB_RELEASE_TAG" in os.environ or "google.colab" in sys.modules
    if IS_COLAB:
        packages = ["easyocr==1.7.2", "pandas>=2.2,<4", "matplotlib>=3.9,<4",
                    "scikit-learn>=1.6,<2", "scipy>=1.14,<2", "tensorboard>=2.19,<3",
                    "onnx>=1.17,<2", "lime==0.2.0.1", "scikit-image>=0.24,<1"]
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *packages], check=True)
    from IPython.display import display, Markdown, Image as DisplayImage
    """)
    code(
        """
    #@title Pengaturan eksperimen
    DATASET_FOLDER = "" #@param {type:"string"}
    GROUPS_CSV = "" #@param {type:"string"}
    DATASET_DRIVE_ID = "1cFmzYLvwNKXKDHCn355QXIp2YV32vukK" #@param {type:"string"}
    DATASET_SHA256 = "05deb1ae7701eb82181c5498375b4e14ad54ffe2b5ad1aa5fbe251f6d132d782"
    LATIH_ULANG = True #@param {type:"boolean"}
    EPOCHS = 20 #@param {type:"integer"}
    BATCH_SIZE = 32 #@param {type:"integer"}
    SEED = 42 #@param {type:"integer"}
    CHECKPOINT_FOLDER = "" #@param {type:"string"}
    FOTO_UJI = "" #@param {type:"string"}
    DATASET_EKSTERNAL = "" #@param {type:"string"}
    JALANKAN_LIME = False #@param {type:"boolean"}
    EKSPOR_ONNX = False #@param {type:"boolean"}
    BUKA_TENSORBOARD = False #@param {type:"boolean"}
    DATASET_BALI = "" #@param {type:"string"}
    LATIH_ATRIBUT = False #@param {type:"boolean"}
    LATIH_PELAT = False #@param {type:"boolean"}
    BANDINGKAN_SINGLE_TASK = False #@param {type:"boolean"}
    EPOCHS_BALI = 10 #@param {type:"integer"}
    OCR_EVALUATION_JSONL = "" #@param {type:"string"}
    BALI_EKSTERNAL = "" #@param {type:"string"}
    UNDUH_HASIL = False #@param {type:"boolean"}

    WORK_ROOT = Path("/content/lajur_oop" if IS_COLAB else os.environ.get("LAJUR_OOP_WORKDIR", "lajur_oop_workspace")).resolve()
    RUN_ID = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d_%H%M%S_%f")
    RUN_DIR = WORK_ROOT / "hasil" / RUN_ID
    RUN_DIR.mkdir(parents=True, exist_ok=False)
    print("Hasil eksperimen:", RUN_DIR)
    print("Mode:", "training baru" if LATIH_ULANG else "memuat checkpoint OOP baru")
    """,
        form=True,
    )
    md("""
    ## 2. Dataset: unduh → periksa → bagi → kunci

    Class berikut memiliki state yang berbeda: konfigurasi menyimpan pengaturan,
    `DriveDataset` menangani arsip, `VehicleDataset` membaca satu gambar, dan
    `DatasetManager` mengatur seluruh dataset. Fungsi kecil dipakai untuk operasi tanpa state.

    Foto korup, file `aug_<nomor>_*`, dan duplikat byte dilaporkan. Grup sumber dan
    gambar identik tidak boleh masuk ke split berbeda. Target pembagian 80/10/10;
    ukuran grup dapat mengubah rasionya. Tanpa CSV grup, independensi sumber belum terjamin.
    """)
    classes(
        "data.py",
        {
            "ExperimentConfig": "Menyimpan parameter dan menyiapkan seed serta CPU/GPU. `frozen=True` mencegah konfigurasi berubah tanpa sengaja.",
            "DriveDataset": "Mengunduh arsip dataset dengan autentikasi resmi, memeriksa checksum, dan menolak path ekstraksi yang keluar dari direktori tujuan.",
            "VehicleDataset": "Turunan `Dataset` PyTorch. `__getitem__` membaca satu foto dan mengubahnya menjadi tensor berukuran 3 × 224 × 224.",
            "DatasetManager": "Memeriksa label, gambar, duplikat, dan grup; menyimpan manifest; menyediakan loader train/val/test. Augmentasi hanya aktif untuk train.",
        },
    )
    code("""
    import pandas as pd
    import matplotlib.pyplot as plt
    config = ExperimentConfig(output=RUN_DIR / "models", epochs=EPOCHS, batch_size=BATCH_SIZE,
                              seed=SEED, tensorboard=True)
    device = config.setup()
    runtime = {"python": platform.python_version(), "torch": str(torch.__version__),
               "device": str(device), "context": "Google Colab" if IS_COLAB else "validasi lokal"}
    if device.type == "cuda":
        runtime["gpu"] = torch.cuda.get_device_name(0)
    display(pd.DataFrame([runtime]))
    if DATASET_FOLDER:
        dataset_root = Path(DATASET_FOLDER).expanduser().resolve()
    elif IS_COLAB:
        source = DriveDataset(DATASET_DRIVE_ID, DATASET_SHA256 or None)
        archive = source.download(WORK_ROOT / "data" / "dataset.zip")
        dataset_root = source.extract(archive, WORK_ROOT / "data" / "dataset")
    else:
        raise ValueError("Isi DATASET_FOLDER dengan lokasi dataset lokal.")
    data = DatasetManager(dataset_root, RUN_DIR / "manifest.json", SEED).prepare(GROUPS_CSV or None)
    display(pd.DataFrame(data.summary()).set_index("kelas"))
    display(pd.DataFrame(data.excluded, columns=["path", "reason"]).groupby("reason").size().rename("dikeluarkan"))
    print("Manifest SHA-256:", data.fingerprint)
    """)
    code("""
    figure, axes = plt.subplots(3, 3, figsize=(10, 8))
    for row_index, label in enumerate(CLASSES):
        examples = [row for row in data.rows if row["label"] == label][:3]
        for axis, row in zip(axes[row_index], examples):
            axis.imshow(open_rgb(image_path(data.root, row["path"])))
            axis.set_title(f"{label} • {row['split']}")
            axis.axis("off")
    figure.suptitle("Contoh dataset setelah pemeriksaan")
    figure.tight_layout()
    figure.savefig(RUN_DIR / "dataset.png", dpi=120)
    plt.show()
    """)
    md("""
    ## 3. Model: input gambar → features → logits

    CNN baru terdiri dari empat convolution, pooling, dan head tiga kelas. MobileNet
    memakai bobot awal ImageNet; head akhirnya dilatih untuk kelas proyek. Keduanya
    menggunakan preprocessing yang sama. `forward()` mengembalikan logits;
    `predict()` mengubah logits menjadi softmax untuk satu foto.
    """)
    classes(
        "models.py",
        {
            "VehicleCNN": "Model CNN baru yang ringkas. Adaptive pooling membuat ukuran fitur akhir mudah diikuti tanpa menghitung flatten berukuran besar.",
            "VehicleClassifier": "Menyatukan pemakaian CNN dan MobileNet melalui `forward`, `predict`, `load`, dan `export_onnx`. Checkpoint memiliki penanda format dan fingerprint manifest.",
        },
    )
    code("""
    sample = open_rgb(image_path(data.root, data.rows[0]["path"]))
    print("Preprocessing train:", image_transform(training=True))
    print("Preprocessing evaluasi:", image_transform())
    for architecture in ("cnn", "mobilenet_v3_small"):
        model = VehicleClassifier(architecture).eval()
        with torch.inference_mode():
            logits = model(image_transform()(sample).unsqueeze(0))
        print(architecture, "parameter:", sum(p.numel() for p in model.parameters()),
              "input: (1, 3, 224, 224), output:", tuple(logits.shape))
    del model
    """)
    md("""
    ## 4. Training: objek memiliki seluruh proses pelatihan

    `ClassifierTrainer` memiliki model, optimizer, loss, dan history. `fit()` hanya
    membaca train dan validation. Checkpoint terbaik dipilih dengan macro-F1 validation;
    early stopping berhenti setelah lima epoch tanpa peningkatan. Test belum dipakai.

    Saat `LATIH_ULANG=False`, isi `CHECKPOINT_FOLDER` dengan folder model dari notebook
    ini, yang memuat `cnn/best.pt` dan `mobilenet_v3_small/best.pt`.
    """)
    classes(
        "training.py",
        {
            "ClassifierTrainer": "`_epoch()` menjalankan satu putaran. `fit()` mengulangnya, mencatat TensorBoard, dan menyimpan checkpoint terbaik secara atomik."
        },
    )
    code("""
    checkpoints, histories = {}, {}
    if not LATIH_ULANG and not CHECKPOINT_FOLDER:
        raise ValueError("Isi CHECKPOINT_FOLDER untuk memakai checkpoint OOP yang sudah dilatih.")
    for architecture in ("cnn", "mobilenet_v3_small"):
        if LATIH_ULANG:
            trainer = ClassifierTrainer(data, config, architecture)
            checkpoints[architecture] = trainer.fit()
            histories[architecture] = trainer.history
        else:
            directory = Path(CHECKPOINT_FOLDER) / architecture
            checkpoints[architecture] = directory / "best.pt"
            VehicleClassifier.load(checkpoints[architecture], fingerprint=data.fingerprint)
            histories[architecture] = json.loads((directory / "history.json").read_text())
        display(pd.DataFrame(histories[architecture]))
    figure, axes = plt.subplots(1, 3, figsize=(14, 4))
    for architecture, history in histories.items():
        frame = pd.DataFrame(history)
        for axis, metric in zip(axes, ("train_loss", "val_loss", "val_macro_f1")):
            axis.plot(frame["epoch"], frame[metric], "o-", label=architecture)
            axis.set(title=metric, xlabel="Epoch")
            axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(RUN_DIR / "training.png", dpi=130)
    plt.show()
    """)
    md("""
    ## 5. Evaluasi: test yang sama untuk dua model

    Accuracy mengukur prediksi benar; macro-F1 merata-ratakan F1 tiga kelas. Laporan
    memuat confusion matrix, ROC/PR one-vs-rest, probabilitas setiap gambar, dan daftar salah.
    Temperature hanya dipelajari dari validation, kemudian dinilai pada test.

    Accuracy CI memakai Wilson 95%. Macro-F1 dan selisih model memakai 1.000 bootstrap
    gambar terstratifikasi. Interval belum mencakup korelasi sesi atau variasi seed training.
    ECE memakai 10 bin; Brier multikelas menghitung jumlah error kuadrat probabilitas (0–2).
    Kurva kelas tanpa positif/negatif ditandai tidak tersedia.
    """)
    classes(
        "evaluation.py",
        {
            "ClassifierEvaluator": "Satu evaluator untuk satu checkpoint. Model tidak dilatih lagi saat evaluasi; seluruh probabilitas dan laporan disimpan agar dapat diperiksa."
        },
    )
    code("""
    evaluators, reports, comparison_rows = {}, {}, []
    for architecture, checkpoint in checkpoints.items():
        evaluator = ClassifierEvaluator(checkpoint, RUN_DIR / "evaluation" / architecture,
                                         fingerprint=data.fingerprint, device=device, seed=SEED)
        report = evaluator.evaluate(data, BATCH_SIZE)
        evaluators[architecture], reports[architecture] = evaluator, report
        latency = evaluator.cpu_latency(sample)
        comparison_rows.append({"model": architecture, "n_test": report["samples"],
            "accuracy": report["accuracy"], "macro_f1": report["macro_f1"],
            "macro_f1_CI95": report["macro_f1_ci95"], "CPU_forward_ms": latency["median_ms"]})
        evaluator.plot(report)
        plt.show()
        display(pd.DataFrame(report["per_class"]).T)
        display(pd.DataFrame([{"mode": "awal", **{k: v for k, v in report["calibration"].items() if k != "bins"}},
            {"mode": "kalibrasi val", **{k: v for k, v in report["calibrated"]["calibration"].items() if k != "bins"}}]))
    comparison = pd.DataFrame(comparison_rows)
    display(comparison)
    comparison.to_csv(RUN_DIR / "comparison.csv", index=False)
    paired = evaluators["cnn"].compare(evaluators["cnn"].predictions, evaluators["mobilenet_v3_small"].predictions)
    print("Selisih MobileNet minus CNN:", paired)
    (RUN_DIR / "paired_bootstrap.json").write_text(json.dumps(paired, indent=2))
    """)
    md("""
    ### Penjelasan LIME, TensorBoard, ONNX, dan Netron

    LIME opsional menjelaskan satu contoh salah dengan confidence tertinggi, atau contoh
    pertama jika semua benar. Input crop/normalisasi sama dengan inferensi. Local R²
    menunjukkan kecocokan surrogate; 256 perturbasi bersifat eksploratif.

    Event TensorBoard tersedia pada folder model. ONNX dapat dibuka di
    [Netron](https://netron.app/) untuk melihat arsitektur; ekspor tidak mengukur akurasi.
    """)
    code("""
    for architecture, evaluator in evaluators.items():
        frame = pd.read_csv(evaluator.output / "test_predictions.csv")
        errors = frame[~frame["correct"]].sort_values("confidence", ascending=False)
        display(errors.head(10))
        if JALANKAN_LIME:
            example = errors.iloc[0] if len(errors) else frame.iloc[0]
            evaluator.explain(open_rgb(image_path(data.root, example["path"])))
            plt.show()
        if EKSPOR_ONNX:
            path = evaluator.model.export_onnx(evaluator.output / f"{architecture}.onnx")
            print("Buka di Netron:", path)
    if BUKA_TENSORBOARD:
        get_ipython().run_line_magic("load_ext", "tensorboard")
        logdir = config.output if LATIH_ULANG else Path(CHECKPOINT_FOLDER)
        get_ipython().run_line_magic("tensorboard", f'--logdir "{logdir}"')
    """)
    md("""
    ### Uji klasifikasi pada dataset eksternal

    Isi `DATASET_EKSTERNAL` dengan folder tiga kelas dari sumber baru. Gambar identik
    dengan dataset utama ditolak. Hash hanya menemukan duplikat byte; independensi
    sesi/kendaraan harus dipastikan saat mengumpulkan data.
    """)
    code("""
    if DATASET_EKSTERNAL:
        external = DatasetManager(DATASET_EKSTERNAL, RUN_DIR / "unused_external_manifest.json")
        external_rows = external.scan()
        if {row["sha256"] for row in external_rows} & {row["sha256"] for row in data.rows}:
            raise ValueError("Dataset eksternal memuat gambar identik dari dataset utama.")
        external_loader = DataLoader(VehicleDataset(external.root, external_rows), batch_size=BATCH_SIZE)
        for architecture, evaluator in evaluators.items():
            predictions = evaluator.predict(external_loader)
            external_report = evaluator.report(predictions, evaluator.temperature)
            evaluator.save_predictions(predictions, "external")
            (evaluator.output / "external_report.json").write_text(json.dumps(external_report, indent=2))
            print(architecture, "external accuracy:", external_report["accuracy"])
    else:
        print("Dataset eksternal belum dipilih.")
    """)
    md("""
    ## 6. Deteksi, OCR pelat, dan pencocokan sintetis

    Klasifikasi satu crop memiliki tiga kelas. Detektor COCO memiliki empat kelas proyek,
    termasuk truk; hasilnya berasal dari model berbeda. OCR menghasilkan kandidat pelat
    beserta bukti crop. Tanpa detektor pelat khusus, skor pelat tidak tersedia dan
    pencocokan sintetis ditahan sampai ada konfirmasi manusia.

    Data administrasi berikut sepenuhnya buatan. Status pajak, pengesahan tahunan, dan
    STNK dihitung terpisah; tidak ada akses pemerintah atau data pemilik kendaraan.
    """)
    classes(
        "verification.py",
        {
            "SyntheticVerifier": "Memeriksa format, bukti confidence, dan ketidaksesuaian atribut sebelum mencocokkan ke rekaman buatan. Ambang contoh memerlukan kalibrasi untuk pemakaian lapangan."
        },
    )
    classes(
        "vision.py",
        {
            "VehicleDetector": "Memuat SSDLite COCO sekali dan mengembalikan box, label, serta score empat jenis kendaraan.",
            "PlateReader": "Memakai detektor pelat jika tersedia, lalu EasyOCR. Mengembalikan NRKB, confidence OCR, box relatif terhadap input, dan bukti gambar.",
            "VehicleAnalyzer": "Menerima objek detector, reader, classifier, dan verifier melalui constructor. Setiap objek dapat dipakai dan diuji secara terpisah.",
        },
    )
    code("""
    detector = VehicleDetector(device=device)
    plate_reader = PlateReader(gpu=device.type == "cuda")
    analyzer = VehicleAnalyzer(detector, plate_reader, evaluators["mobilenet_v3_small"].model)
    photo = open_rgb(FOTO_UJI) if FOTO_UJI else sample
    photo_result = analyzer.image(photo)
    display(detector.draw(photo, [item for item in photo_result["objects"] if item["score"] is not None]))
    display(pd.json_normalize(photo_result["objects"]).drop(columns=["plate.evidence"], errors="ignore"))
    (RUN_DIR / "photo_result.json").write_text(json.dumps(photo_result, indent=2))
    for item in photo_result["objects"]:
        if item.get("plate"):
            display(DisplayImage(data=base64.b64decode(item["plate"]["evidence"].split(",", 1)[1])))
    """)
    code("""
    from PIL import Image, ImageFont
    synthetic_photo = Image.new("RGB", (640, 200), "white")
    font_path = next((path for path in [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
                      Path("C:/Windows/Fonts/arialbd.ttf")] if path.is_file()), None)
    font = ImageFont.truetype(str(font_path), 70) if font_path else ImageFont.load_default(size=64)
    ImageDraw.Draw(synthetic_photo).text((25, 45), "DK 1234 ABC", font=font, fill="black")
    synthetic_photo.save(RUN_DIR / "synthetic_plate.png")
    display(Markdown("**Contoh sintetis untuk memeriksa alur; bukan benchmark lapangan.**"))
    display(synthetic_photo)
    synthetic_plate = plate_reader.read(synthetic_photo)
    print({key: value for key, value in (synthetic_plate or {}).items() if key != "evidence"})
    verifier = analyzer.verifier
    display(pd.DataFrame.from_dict(verifier.records, orient="index"))
    print("Belum dikonfirmasi:", verifier.verify("DK1234ABC", ocr_score=0.99, vehicle_score=0.99))
    print("Dikonfirmasi manusia:", verifier.verify("DK1234ABC", confirmed=True))
    print("Atribut berbeda:", verifier.verify("DK1234ABC", confirmed=True, observed={"vehicle_type": "truck"}))
    """)
    md("""
    ## 7. Benchmark OCR dan detektor

    CER menghitung jumlah edit karakter dibagi jumlah karakter referensi, sehingga
    nilainya dapat melebihi 1 jika terdapat banyak sisipan. Exact match menghitung
    kecocokan NRKB utuh. `quality_flags` membagi hasil per kondisi.

    Untuk end-to-end, berikan boolean ground truth `vehicle_detected`, `type_correct`,
    `plate_localized`, dan `record_correct`. Baris tanpa anotasi lengkap tidak dianggap gagal.
    """)
    classes(
        "benchmarks.py",
        {
            "OCRBenchmark": "Mengolah pasangan ground truth/prediksi; tidak mengarang label benar-salah dari skor model.",
            "DetectionBenchmark": "Mengukur AP satu kelas pelat pada IoU 0,50–0,95 dengan interpolasi 101 titik. Ini bukan replikasi penuh evaluasi COCO.",
        },
    )
    code("""
    synthetic_rows = [{"plate_text": "DK1234ABC", "prediction": synthetic_plate["nrkb"] if synthetic_plate else ""}]
    print("Satu contoh SINTETIS:", OCRBenchmark().evaluate(synthetic_rows))
    if OCR_EVALUATION_JSONL:
        pairs = [json.loads(line) for line in Path(OCR_EVALUATION_JSONL).read_text().splitlines() if line.strip()]
        if any("prediction" not in row for row in pairs):
            ocr_root = Path(DATASET_BALI) if DATASET_BALI else Path(OCR_EVALUATION_JSONL).resolve().parent
            pairs = OCRBenchmark().run(ocr_root, pairs, analyzer)
            (RUN_DIR / "ocr_predictions.json").write_text(json.dumps(pairs, indent=2))
        ocr_report = OCRBenchmark().evaluate(pairs)
        print(json.dumps(ocr_report, indent=2))
        (RUN_DIR / "ocr_benchmark.json").write_text(json.dumps(ocr_report, indent=2))
    else:
        print("Isi OCR_EVALUATION_JSONL: pasangan plate_text,prediction atau anotasi path,plate_text untuk menjalankan OCR.")
    """)
    md("""
    ## 8. Riset Bali opsional: atribut dan detektor pelat

    Dataset tiga kelas tidak memiliki label merek/model/warna atau bbox pelat. Bagian
    ini hanya berjalan jika kamu menyediakan dataset beranotasi dan mengaktifkan training.
    Satu baris `annotations.jsonl` mewakili satu kendaraan. Beberapa kendaraan dalam
    satu gambar memakai baris terpisah dengan group sumber yang sama.

    ```json
    {"path":"images/frame_001.jpg","group":"kamera01_sesi01","vehicle_type":"car","vehicle_bbox":[20,30,600,450],"make":"Toyota","model":"Avanza","color":"white","plate_bbox":[180,320,360,380],"plate_text":"DK1234ABC","quality_flags":["day"]}
    ```

    Kotak memakai piksel gambar asli dengan orientasi EXIF yang sudah dinormalisasi.
    Grup yang berbagi gambar identik disatukan. Target split 70/15/15; test hanya
    dievaluasi sesudah checkpoint dipilih dari validation.
    """)
    classes(
        "annotations.py",
        {
            "AnnotationData": "Memvalidasi gambar, group, bbox, dan hash. Menyimpan manifest dan menolak overlap grup/hash saat uji eksternal.",
            "AttributeDataset": "Membaca crop kendaraan dan label atribut. Label yang tidak tersedia diberi -1 untuk dikeluarkan dari loss.",
            "AttributeClassifier": "Shared backbone MobileNet dengan satu head per atribut. Satu head berarti single-task; beberapa head berarti multi-task.",
            "AttributeTrainer": "Melatih atribut yang memang memiliki label; validation setiap head harus berisi kelas yang dikenal dari train.",
            "PlateDataset": "Mengumpulkan semua bbox pelat dalam satu gambar agar tidak menciptakan negative label dari kendaraan lain di gambar yang sama.",
            "PlateTrainer": "Membuat SSDLite dua kelas, memindahkan backbone/regresi COCO, dan memilih checkpoint dari AP validation. Recognizer OCR tetap memakai EasyOCR publik.",
        },
    )
    code("""
    bali_data = None
    if DATASET_BALI:
        bali_root = Path(DATASET_BALI).expanduser().resolve()
        bali_data = AnnotationData(bali_root, bali_root / "annotations.jsonl").prepare(RUN_DIR / "bali_manifest.jsonl", SEED)
        display(pd.DataFrame(bali_data.rows).groupby("split").size().rename("kendaraan"))
    elif LATIH_ATRIBUT or LATIH_PELAT:
        raise ValueError("Isi DATASET_BALI sebelum mengaktifkan training atribut/pelat.")
    else:
        print("Dataset Bali beranotasi belum dipilih; fitur lanjutan tersedia tanpa mengarang hasil.")
    bali_config = ExperimentConfig(output=RUN_DIR / "bali_models", epochs=EPOCHS_BALI,
                                    batch_size=4, seed=SEED)
    attribute_trainers = {}
    if bali_data and LATIH_ATRIBUT:
        head_sets = [("make", "model", "color")]
        if BANDINGKAN_SINGLE_TASK:
            head_sets.extend([(head,) for head in ("make", "model", "color")])
        for heads in head_sets:
            attribute_trainer = AttributeTrainer(bali_data, bali_config, heads)
            checkpoint = attribute_trainer.fit()
            report = attribute_trainer.evaluate(bali_data.split("test"))
            (checkpoint.parent / "test_report.json").write_text(json.dumps(report, indent=2))
            attribute_trainers["_".join(heads)] = attribute_trainer
            print(heads, json.dumps(report, indent=2))
        analyzer.attribute_model = attribute_trainers["make_model_color"].model
    if bali_data and LATIH_PELAT:
        plate_trainer = PlateTrainer(bali_data, bali_config)
        checkpoint = plate_trainer.fit()
        report = plate_trainer.evaluate(bali_data.split("test"))
        (checkpoint.parent / "test_report.json").write_text(json.dumps(report, indent=2))
        print("Evaluasi pelat:", report)
        plate_reader.plate_detector = plate_trainer.model
    if (LATIH_ATRIBUT or LATIH_PELAT) and FOTO_UJI:
        updated_photo = analyzer.image(photo)
        display(pd.json_normalize(updated_photo["objects"]).drop(columns=["plate.evidence"], errors="ignore"))
        (RUN_DIR / "photo_after_finetuning.json").write_text(json.dumps(updated_photo, indent=2))
    """)
    code("""
    if BALI_EKSTERNAL and bali_data:
        external_root = Path(BALI_EKSTERNAL).expanduser().resolve()
        external_bali = AnnotationData(external_root, external_root / "annotations.jsonl")
        external_bali.check_external(bali_data)
        for name, attribute_trainer in attribute_trainers.items():
            report = attribute_trainer.evaluate(external_bali.rows, external_bali.root)
            (attribute_trainer.output / "external_report.json").write_text(json.dumps(report, indent=2))
            print(name, json.dumps(report, indent=2))
        if LATIH_PELAT:
            report = plate_trainer.evaluate(external_bali.rows, external_bali.root)
            (plate_trainer.output / "external_report.json").write_text(json.dumps(report, indent=2))
            print("Pelat eksternal:", report)
    """)
    md("""
    ## 9. Pemeriksaan alur dan ekspor hasil

    Pemeriksaan kecil berikut memeriksa kontrak program, bukan akurasi riset. Semua
    model, manifest, grafik, CSV, JSON, dan event TensorBoard berada dalam
    direktori hasil. Simpan ZIP sebelum runtime Colab berakhir.
    """)
    code("""
    assert all(sum(item[split] for item in data.summary()) > 0 for split in SPLITS)
    assert verifier.verify("DK1234ABC")["decision"] == "REVIEW"
    assert verifier.verify("DK1234ABC", confirmed=True)["official"] is False
    assert OCRBenchmark().evaluate([{"plate_text": "DK1234ABC", "prediction": "DK1234ABC"}])["overall"]["cer"] == 0
    assert DetectionBenchmark().evaluate([{"target_boxes": [[0,0,10,10]], "predicted_boxes": [[0,0,10,10]], "scores": [1.0]}])["ap50_95"] == 1
    summary = {"implementation": "lajur_oop_from_scratch_v1", "runtime": runtime,
        "run_id": RUN_ID, "fresh_training": LATIH_ULANG, "seed": SEED,
        "manifest_sha256": data.fingerprint, "dataset_counts": data.summary(),
        "classification": comparison_rows, "bali_annotations": bali_data is not None,
        "synthetic_examples_are_field_benchmark": False, "official_administration": False}
    (RUN_DIR / "execution_summary.json").write_text(json.dumps(summary, indent=2))
    import shutil
    result_zip = Path(shutil.make_archive(str(RUN_DIR), "zip", root_dir=RUN_DIR))
    print("Pemeriksaan alur lolos. Arsip hasil:", result_zip, f"({result_zip.stat().st_size / 1024**2:.1f} MB)")
    if IS_COLAB and UNDUH_HASIL:
        from google.colab import files
        files.download(str(result_zip))
    """)
    md("""
    ## Referensi dan batas hasil

    - [MobileNetV3 Small — TorchVision](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.mobilenet_v3_small.html)
    - [SSDLite320 — TorchVision](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)
    - [Parameter dan keluaran EasyOCR](https://www.jaided.ai/easyocr/documentation/)
    - [Metrik klasifikasi — scikit-learn](https://scikit-learn.org/stable/modules/model_evaluation.html)
    - [LIME](https://github.com/marcotcr/lime) · [TensorBoard](https://pytorch.org/docs/stable/tensorboard.html) · [Netron](https://netron.app/)

    Dataset Drive berasal dari arsip proyek; sumber publik awal belum diverifikasi.
    Training klasifikasi, deteksi, OCR, dan pencocokan administrasi adalah
    tugas berbeda. Angka satu tugas tidak boleh dipakai sebagai akurasi tugas lain.
    Dataset Bali serta data eksternal berlabel tetap diperlukan untuk hasil lapangan.
    """)
    notebook = nbformat.v4.new_notebook(
        cells=cells,
        metadata={
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python"},
            "accelerator": "GPU",
            "colab": {
                "name": Path(destination).name,
                "toc_visible": True,
                "provenance": [],
            },
            "lajur": {
                "implementation": "from_scratch_oop_v1",
                "scope": "photo_only",
                "outputs": "run notebook to generate results",
            },
        },
    )
    for index, cell in enumerate(cells):
        cell.id = f"lajur-oop-{index:03d}"
        if cell.cell_type == "code":
            compile(cell.source, f"cell-{index}", "exec")
    nbformat.validate(notebook)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(notebook, destination)
    print(
        json.dumps(
            {
                "notebook": str(destination),
                "cells": len(cells),
                "bytes": destination.stat().st_size,
            }
        )
    )
    return notebook


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", type=Path, default=ROOT / "Lajur_Riset_Lengkap_Colab.ipynb"
    )
    build(parser.parse_args().output)

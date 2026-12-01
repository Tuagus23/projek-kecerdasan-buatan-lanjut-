"""Notebook sections backed by the same objects as the CLI."""


def add_diagnostics_cells(md, code):
    md("""
    ## 6. Pelatihan dengan OOP

    `ClassificationDataModule` memvalidasi manifest dan menyediakan loader. `TrainingConfig` menyimpan konfigurasi, sedangkan `ClassificationTrainer` mengelola model, optimizer, loss, checkpoint terbaik, dan log TensorBoard. Test tidak digunakan saat memilih checkpoint. Pipeline OCR/video tetap memakai objek `ResearchPipeline`, `TemporalTracker`, dan `VerificationService`.

    Alur: **DataModule → Trainer.fit() → checkpoint → Evaluator → Visualizer**. Aktifkan `LATIH_ULANG` untuk eksperimen baru; bawaan notebook membaca arsip CPU satu epoch. Satu epoch belum cukup untuk menilai konvergensi atau overfitting.
    """)
    code("""
    from research.classification import (ClassificationDataModule, ClassificationTrainer, TrainingConfig,
                                         EvaluationExperiment, ModelInspector)
    from research.visualization import ModelVisualizer, ImageModelExplainer
    data_module = ClassificationDataModule(DATA_DIR, MANIFEST)
    visualizer = ModelVisualizer(RUN_DIR / "figures")
    display(pd.DataFrame(data_module.audit()["counts"]).T)
    print(data_module.audit()["limitation"])
    visualizer.distribution(data_module, raw_counts)
    plt.show()
    CHECKPOINT_DIR = RUN_DIR / "classification" if LATIH_ULANG else WORK_ROOT / "artifacts" / "balanced_archive"
    histories = {}
    for architecture in ["cnn", "mobilenet_v3_small"]:
        config = TrainingConfig(architecture=architecture, output=CHECKPOINT_DIR, epochs=EPOCHS,
                                patience=5, batch_size=BATCH_SIZE, seed=SEED, device=DEVICE, tensorboard=True)
        if LATIH_ULANG:
            trainer = ClassificationTrainer(data_module, config)
            checkpoint = trainer.fit()
        else:
            checkpoint = CHECKPOINT_DIR / f"{architecture}.pt"
            print(architecture, "— checkpoint arsip CPU, bobot tidak dilatih ulang di sel ini")
        _, metadata = load_checkpoint(checkpoint)
        display(pd.DataFrame([{"model": architecture, "best_epoch": metadata["best_epoch"],
                               "validation_macro_f1": metadata["validation"]["macro_f1"],
                               "bobot_awal": metadata["pretrained_weights"] or "dari awal"}]))
        histories[architecture] = json.loads((CHECKPOINT_DIR / f"{architecture}_history.json").read_text())
        display(pd.DataFrame(histories[architecture]))
    visualizer.history(histories, archived=not LATIH_ULANG)
    plt.show()

    def run_command(*arguments):
        command = [sys.executable, *map(str, arguments)]
        print("Menjalankan:", " ".join(command), flush=True)
        with (RUN_DIR / "perintah.log").open("a", encoding="utf-8") as log:
            process = subprocess.Popen(command, cwd=WORK_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            for line in process.stdout:
                print(line, end="", flush=True)
                log.write(line)
            if process.wait() != 0:
                raise RuntimeError("Perintah gagal; periksa keluaran di atas.")
    """)
    md("""
    ## 7. Evaluasi dan diagnosis model

    `EvaluationExperiment` memeriksa fingerprint checkpoint, memprediksi validation/test, lalu menulis semua probabilitas dan logits ke CSV. Confusion matrix menampilkan jumlah dan persentase tiap label. Macro-F1 memberi bobot sama untuk setiap kelas; balanced accuracy merata-ratakan recall kelas yang hadir.

    **Ketidakpastian:** Wilson 95% CI untuk accuracy, serta 1.000 bootstrap gambar berpasangan dan terstratifikasi untuk macro-F1 dan selisih kedua model. Interval ini bersyarat pada checkpoint dan komposisi kelas. Metadata sumber/sesi arsip belum lengkap: korelasi gambar dan variasi seed pelatihan belum tercakup.

    **Kalibrasi:** satu temperature positif di-fit pada NLL validation, lalu dinilai pada test. Brier multikelas adalah mean jumlah kuadrat error probabilitas per gambar (rentang 0–2). ECE memakai 10 bin berlebar sama; bin kosong tidak dihitung. Temperatur tidak mengubah argmax. ROC dan PR memakai one-vs-rest; kelas tanpa positif/negatif dinyatakan tidak tersedia. Grafik test bersifat diagnosis, bukan dasar memilih threshold.
    """)
    code("""
    evaluation = EvaluationExperiment(data_module, CHECKPOINT_DIR, RUN_DIR / "evaluation", batch_size=BATCH_SIZE, seed=SEED)
    comparison = evaluation.run(bootstrap_repeats=1000)
    reports = {name: item["test"] for name, item in comparison["models"].items()}
    calibrated_reports = {name: item["test_calibrated"] for name, item in comparison["models"].items()}
    summary = pd.DataFrame([{"model": name, "n_test": report["total"], "accuracy": report["accuracy"],
                             "balanced_accuracy": report["balanced_accuracy"], "macro_f1": report["macro_f1"],
                             "weighted_f1": report["weighted_f1"],
                             "accuracy_CI95": [round(report["accuracy_ci95"][key],4) for key in ["lower","upper"]]}
                            for name, report in reports.items()])
    display(summary.round(4))
    summary.to_csv(RUN_DIR / "perbandingan_model.csv", index=False)
    display(pd.DataFrame(comparison["paired_comparison"].items(), columns=["ukuran", "hasil"]))
    visualizer.comparison(reports, {name: item["cpu_forward"] for name,item in comparison["models"].items()}, comparison["paired_comparison"])
    plt.show()
    for name, report in reports.items():
        print("Metrik per kelas:", name)
        display(pd.DataFrame(report["per_class"]).T.round(4))
    visualizer.confusion(reports)
    plt.show()
    """)
    code("""
    visualizer.ranking_curves(reports)
    plt.show()
    curve_summary = [{"model": name, "kelas": label, "ROC_AUC": curve.get("roc_auc"), "average_precision": curve.get("average_precision"),
                      "tersedia": curve["available"]} for name, report in reports.items() for label, curve in report["curves"].items()]
    display(pd.DataFrame(curve_summary).round(4))
    visualizer.calibration(reports, calibrated_reports, evaluation.predictions)
    plt.show()
    calibration_summary = []
    for name, report in reports.items():
        for mode, current in [("awal",report),("temperature validation",calibrated_reports[name])]:
            calibration_summary.append({"model":name,"mode":mode,**{key:current["calibration"][key] for key in ["temperature","ece","nll","brier_multiclass"]}})
    display(pd.DataFrame(calibration_summary).round(5))
    """)
    md("""
    ### Analisis kesalahan dan LIME

    Gambar salah diurutkan dari confidence tertinggi. LIME menjelaskan satu kesalahan ber-confidence tertinggi per model (atau gambar pertama jika tidak ada kesalahan). Ini pemilihan contoh diagnosis, bukan sampel acak untuk mengukur kualitas penjelasan.

    Superpixel diperturbasi pada **input sesudah preprocessing** sehingga crop dan normalisasi konsisten dengan inferensi asli. Warna menunjukkan koefisien surrogate untuk kelas prediksi. Nilai local R² dilaporkan agar kecocokan aproksimasi bisa dinilai. Dengan 256 perturbasi, hasil bersifat eksploratif; tidak membuktikan hubungan sebab akibat dan dapat berubah menurut seed/segmentasi.
    """)
    code("""
    for name, frame in evaluation.frames.items():
        errors = frame[~frame["correct"]].sort_values("score", ascending=False)
        print(name, "jumlah kesalahan:", len(errors))
        display(errors.head(10))
        if visualizer.errors(frame, DATA_DIR, name) is not None:
            plt.show()
        if JALANKAN_LIME:
            example = errors.iloc[0] if len(errors) else frame.iloc[0]
            print("Contoh LIME:", example["path"], "label:", example["actual"], "prediksi:", example["prediction"])
            explainer = ImageModelExplainer(evaluation.models[name], name, seed=SEED)
            visualizer_figure = explainer.figure(load_rgb(DATA_DIR / example["path"]), visualizer, name, samples=256)
            plt.show()
    """)
    md("""
    ### TensorBoard dan Netron

    Grafik, scalar pelatihan dan histogram bobot disimpan sebagai event TensorBoard. Log arsip diberi folder `archived_cpu`; hasil baru memakai `fresh_training`. Netron membaca ekspor ONNX dari checkpoint yang sama, dengan input tensor yang sudah dinormalisasi. Pemeriksaan ONNX dijalankan setelah ekspor.

    Semua grafik statis disimpan sebagai PNG dan SVG di `figures/`. Aktifkan `BUKA_TENSORBOARD` atau `BUKA_NETRON` untuk viewer interaktif Colab. Viewer memerlukan runtime aktif; grafik tersimpan tetap bisa dibaca tanpa runtime. ONNX dan event ikut dalam ZIP hasil.

    Pilihan alat mengikuti [referensi visualisasi yang Anda berikan](https://machinelearningmastery.com/5-tools-visualizing-machine-learning-models/), dengan implementasi mengacu ke [PyTorch TensorBoard](https://docs.pytorch.org/docs/stable/tensorboard.html), [Netron](https://github.com/lutzroeder/netron), [LIME](https://lime-ml.readthedocs.io/en/latest/lime.html#module-lime.lime_image), dan [metrik scikit-learn](https://scikit-learn.org/stable/modules/model_evaluation.html#classification-metrics).
    """)
    code("""
    inspector = ModelInspector(RUN_DIR / "model_inspection")
    onnx_paths = {}
    for name, model in evaluation.models.items():
        onnx_paths[name] = inspector.export(model, name, histories[name], archived=not LATIH_ULANG)
        print("ONNX terverifikasi:", onnx_paths[name].name, "—", f"{onnx_paths[name].stat().st_size/1024**2:.2f} MB")
    if BUKA_TENSORBOARD:
        get_ipython().run_line_magic("load_ext", "tensorboard")
        get_ipython().run_line_magic("tensorboard", f'--logdir "{RUN_DIR / "model_inspection" / "tensorboard"}"')
    if BUKA_NETRON:
        import netron
        netron.start(str(onnx_paths["cnn"]), address=("127.0.0.1", 8081), browse=False)
        if IS_COLAB:
            from google.colab import output
            output.serve_kernel_port_as_iframe(8081, height=650)
        else:
            print("Viewer Netron lokal: http://127.0.0.1:8081")
    """)

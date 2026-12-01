import argparse
import json
from pathlib import Path

from research.pipeline import ResearchPipeline
from research.verification import normalize_plate
from vehicle_model import load_rgb


def main():
    parser = argparse.ArgumentParser(description="Inferensi foto, video, atau benchmark OCR dari terminal.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--kind", choices=("photo", "video", "ocr-batch"), default="photo")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--data", type=Path, help="Direktori gambar untuk anotasi ocr-batch")
    parser.add_argument("--sample-fps", type=float, default=1)
    parser.add_argument("--max-seconds", type=int, default=120)
    args = parser.parse_args()
    if not 0.25 <= args.sample_fps <= 2:
        parser.error("Gunakan sampling 0,25 sampai 2 FPS.")
    pipeline = ResearchPipeline()
    if args.kind == "video":
        result = pipeline.video(args.source, sample_fps=args.sample_fps, max_seconds=args.max_seconds,
                                progress=print, on_frame=lambda entry: print(json.dumps(entry), flush=True))
    elif args.kind == "photo":
        result = pipeline.image(load_rgb(args.source), print)
    else:
        if args.data is None:
            parser.error("ocr-batch memerlukan --data.")
        from research.data import safe_image
        from research.metrics import ocr_metrics
        pipeline.load(print)
        rows = [json.loads(line) for line in args.source.read_text(encoding="utf-8").splitlines() if line.strip()]
        predictions = []
        for row in rows:
            if not row.get("plate_text"):
                continue
            photo = load_rgb(safe_image(args.data, row["path"]))
            if row.get("vehicle_bbox"):
                photo = photo.crop(row["vehicle_bbox"])
            candidate = pipeline.read_plate(photo)
            predictions.append({**row, "prediction": candidate["nrkb"] if candidate else "",
                                "confidence": candidate["confidence"] if candidate else None})
        result = {"metrics": ocr_metrics(predictions), "predictions": predictions,
                  "protocol": "OCR over supplied vehicle crops; not end-to-end vehicle detection"}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Hasil: {args.output}")


if __name__ == "__main__":
    main()

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research.pipeline import ResearchPipeline


def main():
    output = ROOT / "artifacts" / "research" / "validation"
    output.mkdir(parents=True, exist_ok=True)
    photo = Image.new("RGB", (640, 200), "white")
    draw = ImageDraw.Draw(photo)
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 70)
    draw.text((35, 45), "DK 1234 ABC", fill="black", font=font)
    photo.save(output / "synthetic-plate.png")
    pipeline = ResearchPipeline()
    first = pipeline.image(photo, print)
    assert any(item["plate"]["nrkb"] == "DK1234ABC" for item in first["objects"] if item.get("plate")), first
    report = {"fixture": "synthetic plate for photo checks, not a Bali benchmark",
              "photo": first, "checks": {"actual_ocr_exact_match": True}}
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["checks"]), flush=True)


if __name__ == "__main__": main()

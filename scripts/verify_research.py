import json
import sys
from pathlib import Path

import cv2
import numpy as np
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
    writer = cv2.VideoWriter(str(output / "synthetic-video.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 3, photo.size)
    for _ in range(9): writer.write(cv2.cvtColor(np.array(photo), cv2.COLOR_RGB2BGR))
    writer.release()
    video = pipeline.video(output / "synthetic-video.mp4", sample_fps=1, progress=print)
    assert len(video["frames"]) == 3
    assert any(track.get("consensus", {}).get("count") == 3 for track in video["tracks"])
    report = {"fixture": "synthetic text/video for functional checks, not a Bali benchmark",
              "photo": first, "video": video, "checks": {"actual_ocr_exact_match": True, "video_samples": 3, "temporal_consensus": True}}
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["checks"]), flush=True)


if __name__ == "__main__": main()

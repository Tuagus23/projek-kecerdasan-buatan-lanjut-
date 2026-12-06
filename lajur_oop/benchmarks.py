"""Evaluasi OCR dan detektor pelat dengan ground truth yang diberikan pengguna."""

import math
from collections import defaultdict

import numpy as np

from .data import image_path, open_rgb
from .verification import plate_syntax


def box_iou(first, second):
    width = max(0, min(first[2], second[2]) - max(first[0], second[0]))
    height = max(0, min(first[3], second[3]) - max(first[1], second[1]))
    intersection = width * height
    areas = [
        max(0, box[2] - box[0]) * max(0, box[3] - box[1]) for box in (first, second)
    ]
    union = sum(areas) - intersection
    return intersection / union if union else 0.0



def edit_distance(reference, prediction):
    previous = list(range(len(prediction) + 1))
    for row, expected in enumerate(reference, 1):
        current = [row]
        for col, observed in enumerate(prediction, 1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[col] + 1,
                    previous[col - 1] + (expected != observed),
                )
            )
        previous = current
    return previous[-1]


class OCRBenchmark:
    """CER, kecocokan utuh, dan kondisi sulit pada foto berlabel."""

    def run(self, root, rows, analyzer):
        results = []
        for row in rows:
            if row.get("split") in ("train", "val", "validation"):
                raise ValueError("Benchmark OCR hanya menerima anotasi evaluasi.")
            output = analyzer.image(open_rgb(image_path(root, row["path"])))
            objects = output["objects"]
            vehicle_box = row.get("vehicle_bbox")
            if vehicle_box:
                selected = max(
                    objects,
                    key=lambda item: box_iou(item["box"], vehicle_box),
                    default=None,
                )
                if selected and box_iou(selected["box"], vehicle_box) < 0.5:
                    selected = None
            elif len(objects) <= 1:
                selected = objects[0] if objects else None
            else:
                raise ValueError(
                    "Berikan vehicle_bbox untuk mencocokkan beberapa kendaraan pada satu gambar."
                )
            plate = selected.get("plate") if selected else None
            result = {
                **row,
                "prediction": plate["nrkb"] if plate else "",
                "confidence": plate["confidence"] if plate else 0.0,
            }
            if vehicle_box:
                result["vehicle_detected"] = bool(
                    selected and selected.get("source") != "ocr_only"
                )
            if row.get("vehicle_type"):
                result["type_correct"] = bool(
                    selected and selected["label"] == row["vehicle_type"]
                )
            if row.get("plate_bbox"):
                plate_box = None
                if plate:
                    x, y = selected["box"][:2]
                    plate_box = [
                        plate["box"][0] + x,
                        plate["box"][1] + y,
                        plate["box"][2] + x,
                        plate["box"][3] + y,
                    ]
                result["plate_localized"] = bool(
                    plate_box and box_iou(plate_box, row["plate_bbox"]) >= 0.5
                )
            results.append(result)
        return results

    def _metrics(self, rows):
        if any(
            not isinstance(row.get("plate_text"), str) or not row["plate_text"].strip()
            for row in rows
        ):
            raise ValueError("Ground truth OCR harus berupa teks yang terisi.")
        references = [plate_syntax(row["plate_text"])["nrkb"] for row in rows]
        predictions = [plate_syntax(row.get("prediction", ""))["nrkb"] for row in rows]
        if not references or any(not value for value in references):
            raise ValueError("Evaluasi OCR memerlukan ground truth yang tidak kosong.")
        errors = sum(edit_distance(a, b) for a, b in zip(references, predictions))
        return {
            "samples": len(rows),
            "exact_plate_match": sum(a == b for a, b in zip(references, predictions))
            / len(rows),
            "cer": errors / sum(map(len, references)),
            "edit_operations": errors,
        }

    def evaluate(self, rows):
        report = {"overall": self._metrics(rows), "conditions": {}}
        conditions = sorted(
            {flag for row in rows for flag in row.get("quality_flags", [])}
        )
        for condition in conditions:
            report["conditions"][condition] = self._metrics(
                [row for row in rows if condition in row.get("quality_flags", [])]
            )
        stages = (
            "vehicle_detected",
            "type_correct",
            "plate_localized",
            "record_correct",
        )
        complete = [
            row for row in rows if all(type(row.get(key)) is bool for key in stages)
        ]
        successes = sum(
            all(row[key] for key in stages)
            and plate_syntax(row["plate_text"])["nrkb"]
            == plate_syntax(row.get("prediction", ""))["nrkb"]
            for row in complete
        )
        report["end_to_end"] = {
            "annotated": len(complete),
            "total": len(rows),
            "success_rate": successes / len(complete) if complete else None,
        }
        return report


class DetectionBenchmark:
    """AP satu kelas pelat, interpolasi 101 titik; bukan implementasi penuh COCO."""

    def evaluate(self, records):
        total = sum(len(row["target_boxes"]) for row in records)
        predictions = sorted(
            [
                (float(score), index, box)
                for index, row in enumerate(records)
                for score, box in zip(
                    row["scores"], row["predicted_boxes"], strict=True
                )
            ],
            key=lambda item: item[0],
            reverse=True,
        )
        if any(
            not math.isfinite(item[0]) or not 0 <= item[0] <= 1 for item in predictions
        ):
            raise ValueError("Skor detektor harus terbatas pada 0..1.")
        if not total:
            return {
                "available": False,
                "ground_truth_boxes": 0,
                "predictions": len(predictions),
            }
        values = []
        for threshold in np.linspace(0.5, 0.95, 10):
            used = defaultdict(set)
            true_positives = []
            for _, image_index, box in predictions:
                targets = records[image_index]["target_boxes"]
                overlaps = [
                    (box_iou(box, target), i)
                    for i, target in enumerate(targets)
                    if i not in used[image_index]
                ]
                overlap, target_index = max(overlaps, default=(0, -1))
                matched = overlap >= threshold
                true_positives.append(int(matched))
                if matched:
                    used[image_index].add(target_index)
            tp = np.cumsum(true_positives)
            precision = tp / np.arange(1, len(tp) + 1)
            recall = tp / total
            ap = np.mean(
                [
                    max(precision[recall >= level], default=0)
                    for level in np.linspace(0, 1, 101)
                ]
            )
            values.append(float(ap))
        return {
            "available": True,
            "ap50": values[0],
            "ap50_95": float(np.mean(values)),
            "ground_truth_boxes": total,
            "predictions": len(predictions),
            "protocol": "one-class AP; IoU .50:.05:.95; 101 recall points; no COCO area/maxDets protocol",
        }

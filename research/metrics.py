from collections import defaultdict
import math

from research.tracking import iou
from research.verification import normalize_plate


def edit_distance(a, b):
    row = list(range(len(b) + 1))
    for i, first in enumerate(a, 1):
        next_row = [i]
        for j, second in enumerate(b, 1):
            next_row.append(
                min(next_row[-1] + 1, row[j] + 1, row[j - 1] + (first != second))
            )
        row = next_row
    return row[-1]


def ocr_metrics(rows):
    if not rows:
        raise ValueError(
            "Evaluasi memerlukan paling sedikit satu pasangan ground truth dan prediksi."
        )
    references = [normalize_plate(row["plate_text"]) for row in rows]
    predictions = [normalize_plate(row.get("prediction", "")) for row in rows]
    if any(not text for text in references):
        raise ValueError("Ground truth OCR tidak boleh kosong.")
    errors = sum(edit_distance(a, b) for a, b in zip(references, predictions))
    count = sum(map(len, references))
    return {
        "samples": len(rows),
        "exact_plate_match": sum(a == b for a, b in zip(references, predictions))
        / len(rows),
        "cer": errors / count,
        "character_accuracy": max(0.0, 1 - errors / count),
        "edit_operations": errors,
        "reference_characters": count,
    }


class OCRBenchmark:
    STAGES = ("vehicle_detected", "type_correct", "plate_localized", "record_correct")

    def evaluate(self, rows):
        report = {"overall": ocr_metrics(rows), "conditions": {}}
        for condition in sorted(
            {flag for row in rows for flag in row.get("quality_flags", [])}
        ):
            report["conditions"][condition] = ocr_metrics(
                [row for row in rows if condition in row.get("quality_flags", [])]
            )
        annotated = [
            row
            for row in rows
            if all(type(row.get(key)) is bool for key in self.STAGES)
        ]
        successful = sum(
            all(row[key] for key in self.STAGES)
            and normalize_plate(row["plate_text"])
            == normalize_plate(row.get("prediction", ""))
            for row in annotated
        )
        report["end_to_end_rate"] = successful / len(annotated) if annotated else None
        report["end_to_end_coverage"] = {
            "annotated": len(annotated),
            "total": len(rows),
            "fraction": len(annotated) / len(rows),
        }
        report["end_to_end_note"] = (
            "Rate uses only rows with boolean ground truth for every stage; missing annotations are unavailable, not failures."
        )
        tracks = defaultdict(list)
        for row in rows:
            if row.get("track_id") is not None:
                tracks[(row.get("session", ""), row["track_id"])].append(row)
        if tracks:
            consensus = []
            for key, observations in tracks.items():
                truth = {normalize_plate(row["plate_text"]) for row in observations}
                if len(truth) != 1:
                    raise ValueError(f"Ground truth berbeda dalam satu track: {key}")
                votes = defaultdict(float)
                for row in observations:
                    prediction = normalize_plate(row.get("prediction", ""))
                    confidence = row.get("confidence")
                    if confidence is None:
                        confidence = 0.0
                    if (
                        not isinstance(confidence, (int, float))
                        or not math.isfinite(confidence)
                        or not 0 <= confidence <= 1
                    ):
                        raise ValueError("Confidence OCR harus terbatas pada 0..1.")
                    if prediction and confidence > 0:
                        votes[prediction] += confidence
                consensus.append(
                    {
                        "plate_text": next(iter(truth)),
                        "prediction": max(votes, key=votes.get) if votes else "",
                    }
                )
            report["track_consensus"] = ocr_metrics(consensus)
            report["single_frame_tracked"] = ocr_metrics(
                [row for row in rows if row.get("track_id") is not None]
            )
        return report


def classification_metrics(actual, predicted, classes):
    matrix = [[0] * (len(classes) + 1) for _ in classes]
    for truth, guess in zip(actual, predicted, strict=True):
        if truth in classes:
            matrix[classes.index(truth)][
                classes.index(guess) if guess in classes else len(classes)
            ] += 1
    per_class = {}
    for index, label in enumerate(classes):
        correct = matrix[index][index]
        support = sum(matrix[index])
        selected = sum(row[index] for row in matrix)
        per_class[label] = {
            "support": support,
            "precision": correct / selected if selected else 0,
            "recall": correct / support if support else 0,
            "f1": 2 * correct / (support + selected) if support + selected else 0,
        }
    total = sum(map(sum, matrix))
    return {
        "accuracy": sum(matrix[i][i] for i in range(len(classes))) / total
        if total
        else None,
        "macro_f1": sum(row["f1"] for row in per_class.values()) / len(classes)
        if classes
        else None,
        "per_class": per_class,
        "confusion_matrix": matrix,
        "class_order": classes,
        "prediction_order": [*classes, "unknown"],
        "samples": total,
        "unseen_truth": sum(value not in classes for value in actual),
    }


def _detection_ap(records, thresholds=None):
    thresholds = thresholds or [0.5 + i * 0.05 for i in range(10)]
    classes = sorted({obj["label"] for row in records for obj in row["truth"]})
    per_class = {}
    for label in classes:
        support = sum(
            sum(obj["label"] == label for obj in row["truth"]) for row in records
        )
        predictions = sorted(
            [
                (obj["score"], index, obj)
                for index, row in enumerate(records)
                for obj in row["predictions"]
                if obj["label"] == label
            ],
            key=lambda item: -item[0],
        )
        aps = []
        for threshold in thresholds:
            matched = defaultdict(set)
            tp, fp, points = 0, 0, []
            for _, index, obj in predictions:
                candidates = [
                    (iou(obj["box"], truth["box"]), j)
                    for j, truth in enumerate(records[index]["truth"])
                    if truth["label"] == label and j not in matched[index]
                ]
                overlap, target = max(candidates, default=(0, -1))
                if overlap >= threshold:
                    tp += 1
                    matched[index].add(target)
                else:
                    fp += 1
                points.append((tp / support, tp / (tp + fp)))
            aps.append(
                sum(
                    max((p for r, p in points if r >= recall / 100), default=0)
                    for recall in range(101)
                )
                / 101
            )
        per_class[label] = {
            "support": support,
            "ap50": aps[0],
            "ap50_95": sum(aps) / len(aps),
        }
    return {
        "per_class": per_class,
        "map50": sum(v["ap50"] for v in per_class.values()) / len(classes)
        if classes
        else None,
        "map50_95": sum(v["ap50_95"] for v in per_class.values()) / len(classes)
        if classes
        else None,
        "protocol": "101-point interpolated AP; supplied predictions only; not COCO size/maxDets evaluation",
    }


class DetectionEvaluator:
    def evaluate(
        self, records, *, thresholds=None, score_threshold=0.5, iou_threshold=0.5
    ):
        if not 0 <= score_threshold <= 1 or not 0 < iou_threshold <= 1:
            raise ValueError("Ambang score/IoU tidak valid.")
        report = _detection_ap(records, thresholds)
        tp = fp = fn = 0
        for row in records:
            matched = set()
            selected = sorted(
                (p for p in row["predictions"] if p["score"] >= score_threshold),
                key=lambda p: -p["score"],
            )
            for prediction in selected:
                candidates = [
                    (iou(prediction["box"], target["box"]), index)
                    for index, target in enumerate(row["truth"])
                    if index not in matched and target["label"] == prediction["label"]
                ]
                overlap, index = max(candidates, default=(0, -1))
                if overlap >= iou_threshold:
                    tp += 1
                    matched.add(index)
                else:
                    fp += 1
            fn += len(row["truth"]) - len(matched)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else None
        report["operating_point"] = {
            "score_threshold": score_threshold,
            "iou_threshold": iou_threshold,
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "precision": precision,
            "recall": recall,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        }
        return report


def detection_metrics(records, thresholds=None):
    return DetectionEvaluator().evaluate(records, thresholds=thresholds)

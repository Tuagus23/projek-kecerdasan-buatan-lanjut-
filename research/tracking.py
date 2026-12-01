from collections import defaultdict

import numpy as np
from scipy.optimize import linear_sum_assignment


def iou(a, b):
    intersection = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    area = lambda box: max(0, box[2] - box[0]) * max(0, box[3] - box[1])
    union = area(a) + area(b) - intersection
    return intersection / union if union else 0.0


class TemporalTracker:
    """IoU + Hungarian baseline; IDs may switch under occlusion."""

    def __init__(self, threshold=0.25, max_age=2.0):
        self.threshold, self.max_age = threshold, max_age
        self.tracks = {}
        self.next_id = 1

    def update(self, detections, timestamp):
        active = [track for track in self.tracks.values() if 0 <= timestamp - track["last_seen"] <= self.max_age]
        assigned = {}
        if active and detections:
            cost = np.ones((len(active), len(detections)))
            for i, track in enumerate(active):
                for j, detection in enumerate(detections):
                    if track["label"] == detection["label"]:
                        cost[i, j] = 1 - iou(track["box"], detection["box"])
            rows, columns = linear_sum_assignment(cost)
            for row, column in zip(rows, columns):
                if 1 - cost[row, column] >= self.threshold:
                    assigned[int(column)] = active[int(row)]
        for index, detection in enumerate(detections):
            track = assigned.get(index)
            if track is None:
                track = {"id": self.next_id, "label": detection["label"], "first_seen": timestamp,
                         "observations": 0, "votes": defaultdict(float), "readings": defaultdict(int)}
                self.tracks[self.next_id] = track
                self.next_id += 1
            track.update(box=detection["box"], last_seen=timestamp)
            track["observations"] += 1
            plate = detection.get("plate")
            if plate and plate.get("valid"):
                nrkb = plate["nrkb"]
                track["votes"][nrkb] += max(0.0, min(1.0, plate["confidence"]))
                track["readings"][nrkb] += 1
            detection["track_id"] = track["id"]
            if track["votes"]:
                nrkb = max(track["votes"], key=track["votes"].get)
                detection["consensus"] = {"nrkb": nrkb, "count": track["readings"][nrkb],
                                          "share": track["votes"][nrkb] / sum(track["votes"].values())}
        return detections

    def summary(self):
        output = []
        for track in self.tracks.values():
            item = {key: value for key, value in track.items() if key not in ("votes", "readings")}
            if track["votes"]:
                nrkb = max(track["votes"], key=track["votes"].get)
                item["consensus"] = {"nrkb": nrkb, "count": track["readings"][nrkb],
                                     "share": track["votes"][nrkb] / sum(track["votes"].values())}
            output.append(item)
        return output

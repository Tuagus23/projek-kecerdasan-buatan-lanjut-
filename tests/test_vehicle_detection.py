import unittest
from unittest.mock import Mock

import torch
from PIL import Image

from vehicle_detection import DETECTION_WEIGHTS, detect_vehicles, draw_detections


class VehicleDetectionTests(unittest.TestCase):
    def test_maps_supported_objects_and_restores_box_coordinates(self):
        categories = DETECTION_WEIGHTS.meta["categories"]
        labels = [categories.index(name) for name in ("motorcycle", "person", "bus", "car")]
        model = Mock(return_value=[{
            "labels": torch.tensor(labels),
            "scores": torch.tensor([0.7, 0.99, 0.49, 0.8]),
            "boxes": torch.tensor([[1, 2, 6, 10]] * 4),
        }])
        image = Image.new("RGB", (3200, 1600))

        detections = detect_vehicles(model, image)

        self.assertEqual([item.label for item in detections], ["car", "motorbike"])
        self.assertEqual(detections[1].box, (2, 4, 12, 20))
        tensor = model.call_args.args[0][0]
        self.assertEqual(tuple(tensor.shape), (3, 800, 1600))

    def test_draws_numbered_boxes_without_changing_source_photo(self):
        categories = DETECTION_WEIGHTS.meta["categories"]
        model = Mock(return_value=[{
            "labels": torch.tensor([categories.index("motorcycle")]),
            "scores": torch.tensor([0.7]),
            "boxes": torch.tensor([[20, 30, 65, 90]]),
        }])
        image = Image.new("RGB", (100, 100))
        preview = draw_detections(image, detect_vehicles(model, image), {"motorbike": "Motor"})

        self.assertEqual(preview.size, image.size)
        self.assertNotEqual(preview.tobytes(), image.tobytes())
        self.assertIsNone(image.getbbox())

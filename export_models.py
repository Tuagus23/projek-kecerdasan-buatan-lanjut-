import argparse
import tempfile
from pathlib import Path

import onnx
import torch
from torch import nn
from torchvision.models.detection.image_list import ImageList

from vehicle_detection import VEHICLE_LABELS, build_detector
from vehicle_model import CLASSES, MOBILENET_WEIGHTS, load_checkpoint


class BrowserClassifier(nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model
        transform = MOBILENET_WEIGHTS.transforms()
        self.register_buffer("mean", torch.tensor(transform.mean).reshape(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(transform.std).reshape(1, 3, 1, 1))

    def forward(self, image):
        return self.model((image - self.mean) / self.std).softmax(dim=-1)


class BrowserDetector(nn.Module):
    def __init__(self, model):
        super().__init__()
        self.backbone = model.backbone
        self.head = model.head
        self.box_coder = model.box_coder
        self.register_buffer("mean", torch.tensor(model.transform.image_mean).reshape(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(model.transform.image_std).reshape(1, 3, 1, 1))

        category_ids = {name: category for category, name in VEHICLE_LABELS.items()}
        self.register_buffer("category_ids", torch.tensor([category_ids[name] for name in (*CLASSES, "truck")]))

        # The SSD input is fixed at 320 x 320, so all photos share these anchor boxes.
        sample = torch.zeros(1, 3, 320, 320)
        with torch.no_grad():
            features = list(self.backbone(sample).values())
        anchors, = model.anchor_generator(ImageList(sample, [(320, 320)]), features)
        self.register_buffer("anchors", anchors)

    def forward(self, image):
        features = self.backbone((image - self.mean) / self.std)
        output = self.head(list(features.values()))
        boxes = self.box_coder.decode_single(output["bbox_regression"][0], self.anchors)
        scores = output["cls_logits"][0].softmax(dim=-1).index_select(-1, self.category_ids)
        return boxes.clamp(0.0, 320.0) / 320.0, scores


def export_model(model, size, output_names, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        candidate = Path(temporary) / destination.name
        with torch.no_grad():
            torch.onnx.export(
                model.eval(),
                (torch.zeros(1, 3, size, size),),
                candidate,
                input_names=["image"],
                output_names=output_names,
                opset_version=17,
                dynamo=False,
            )
        onnx.checker.check_model(str(candidate))
        candidate.replace(destination)
    print(f"{destination} ({destination.stat().st_size:,} bytes)")


def main():
    args = argparse.ArgumentParser(description="Ekspor model kendaraan untuk inferensi lokal di browser.")
    args.add_argument("--checkpoint", type=Path, default=Path("artifacts/balanced_archive/mobilenet_v3_small.pt"))
    args.add_argument("--output", type=Path, default=Path("web/public/models"))
    config = args.parse_args()

    torch.set_num_threads(4)
    classifier, metadata = load_checkpoint(config.checkpoint)
    if metadata["architecture"] != "mobilenet_v3_small":
        args.error("--checkpoint harus berisi MobileNetV3 Small.")

    export_model(BrowserClassifier(classifier), 224, ["scores"], config.output / "classifier.onnx")
    detector = build_detector()
    export_model(BrowserDetector(detector), 320, ["boxes", "scores"], config.output / "detector.onnx")


if __name__ == "__main__":
    main()

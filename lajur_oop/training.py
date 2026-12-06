"""Training hanya membaca train/val; test dipakai sesudah checkpoint dipilih."""

import json
import os
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import f1_score
from torch import nn

from .data import CLASSES
from .models import VehicleClassifier, save_checkpoint


class ClassifierTrainer:
    """Memiliki model, optimizer, riwayat epoch, dan checkpoint terbaik."""

    def __init__(self, data, config, architecture="cnn", pretrained=True):
        self.data = data
        self.config = config
        self.device = config.setup()
        self.model = VehicleClassifier(architecture, pretrained).to(self.device)
        learning_rate = 0.0003 if self.model.pretrained else 0.001
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=learning_rate)
        self.criterion = nn.CrossEntropyLoss(label_smoothing=0.1)
        self.output = Path(config.output) / architecture
        self.output.mkdir(parents=True, exist_ok=True)
        self.checkpoint = self.output / "best.pt"
        self.history = []

    def _epoch(self, loader, training):
        self.model.train(training)
        total_loss, actual, predicted = 0.0, [], []
        with torch.set_grad_enabled(training):
            for images, labels, _ in loader:
                images, labels = images.to(self.device), labels.to(self.device)
                if training:
                    self.optimizer.zero_grad(set_to_none=True)
                logits = self.model(images)
                loss = self.criterion(logits, labels)
                if training:
                    loss.backward()
                    self.optimizer.step()
                total_loss += float(loss.detach()) * len(labels)
                actual.extend(labels.cpu().tolist())
                predicted.extend(logits.detach().argmax(1).cpu().tolist())
        return {
            "loss": total_loss / len(actual),
            "accuracy": float(np.mean(np.array(actual) == predicted)),
            "macro_f1": float(
                f1_score(
                    actual,
                    predicted,
                    labels=range(len(CLASSES)),
                    average="macro",
                    zero_division=0,
                )
            ),
        }

    def fit(self):
        train_loader = self.data.loader("train", self.config.batch_size)
        val_loader = self.data.loader("val", self.config.batch_size)
        best_score, best_epoch = -1.0, 0
        writer = None
        self.history.clear()
        if self.config.tensorboard:
            from torch.utils.tensorboard import SummaryWriter

            directory = str((self.output / "tensorboard").resolve())
            if os.name == "nt":
                directory = "\\\\?\\" + directory
            writer = SummaryWriter(directory)
        try:
            for epoch in range(1, self.config.epochs + 1):
                train = self._epoch(train_loader, training=True)
                validation = self._epoch(val_loader, training=False)
                entry = {
                    "epoch": epoch,
                    **{f"train_{k}": v for k, v in train.items()},
                    **{f"val_{k}": v for k, v in validation.items()},
                }
                self.history.append(entry)
                (self.output / "history.json").write_text(
                    json.dumps(self.history, indent=2), encoding="utf-8"
                )
                if writer:
                    for key, value in entry.items():
                        if key != "epoch":
                            writer.add_scalar(key, value, epoch)
                    writer.flush()
                print(
                    f"{self.model.architecture}: epoch {epoch}/{self.config.epochs}, "
                    f"loss={train['loss']:.4f}, val F1={validation['macro_f1']:.4f}",
                    flush=True,
                )
                if validation["macro_f1"] > best_score:
                    best_score, best_epoch = validation["macro_f1"], epoch
                    save_checkpoint(
                        {
                            "kind": "lajur_oop_classifier",
                            "version": 1,
                            "architecture": self.model.architecture,
                            "classes": list(CLASSES),
                            "model_state": self.model.state_dict(),
                            "optimizer_state": self.optimizer.state_dict(),
                            "manifest_sha256": self.data.fingerprint,
                            "best_epoch": epoch,
                            "validation": validation,
                            "pretrained": self.model.pretrained,
                            "seed": self.config.seed,
                        },
                        self.checkpoint,
                    )
                if epoch - best_epoch >= self.config.patience:
                    break
        finally:
            if writer:
                writer.close()
        self.model, _ = VehicleClassifier.load(
            self.checkpoint, self.device, self.data.fingerprint
        )
        return self.checkpoint

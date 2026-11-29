import csv
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from vehicle_data import CLASSES, SPLITS, prepare_manifest, read_external_data, read_manifest


class VehicleDataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data_dir = self.root / "photos"
        self.manifest = self.root / "splits" / "manifest.csv"
        self.color = 0
        for label in CLASSES:
            (self.data_dir / label).mkdir(parents=True)

    def image(self, name):
        self.color += 1
        path = self.data_dir / name
        Image.new("RGB", (8, 8), (self.color, 40, 80)).save(path)
        return path

    def make_images(self, count):
        for label in CLASSES:
            for index in range(count):
                self.image(f"{label}/{index}.png")

    def write_groups(self, groups):
        path = self.root / "groups.csv"
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(("path", "group"))
            writer.writerows(groups)
        return path

    def test_locked_manifest_and_checksum_validation(self):
        self.make_images(10)
        first = prepare_manifest(self.data_dir, self.manifest, 42)
        self.assertEqual(first, prepare_manifest(self.data_dir, self.manifest, 42))
        self.assertEqual(first, read_manifest(self.data_dir, self.manifest))
        self.assertEqual(
            {(split, label) for split in SPLITS for label in CLASSES},
            {(row["split"], row["label"]) for row in first},
        )
        snapshot = self.manifest.read_bytes()
        self.image("bus/new.png")
        self.assertEqual(first, read_manifest(self.data_dir, self.manifest))
        with self.assertRaisesRegex(ValueError, "sudah dikunci"):
            prepare_manifest(self.data_dir, self.manifest, 42)
        self.assertEqual(snapshot, self.manifest.read_bytes())

        self.image(first[0]["path"])
        with self.assertRaisesRegex(ValueError, "berubah sejak manifest dibuat"):
            read_manifest(self.data_dir, self.manifest)

    def test_can_exclude_legacy_augmented_files_before_split(self):
        self.make_images(3)
        generated = self.image("bus/aug_14_1.png")
        self.image("bus/aug_name.png")
        with self.assertLogs("vehicle_data", level="WARNING"):
            rows = prepare_manifest(self.data_dir, self.manifest, 42, exclude_generated=True)
        found = {row["path"] for row in rows}
        self.assertEqual(len(found), 10)
        self.assertNotIn("bus/aug_14_1.png", found)
        self.assertIn("bus/aug_name.png", found)
        self.assertTrue(generated.is_file())

    def test_corruption_duplicates_and_groups(self):
        self.make_images(6)
        (self.data_dir / "bus/z-copy.png").write_bytes((self.data_dir / "bus/0.png").read_bytes())
        (self.data_dir / "car/conflicting.png").write_bytes((self.data_dir / "bus/1.png").read_bytes())
        (self.data_dir / "motorbike/broken.png").write_bytes(b"invalid image")
        groups = self.write_groups(
            (
                ("bus/0.png", "session_a"),
                ("motorbike/0.png", "session_a"),
                ("bus/z-copy.png", "session_b"),
                ("car/0.png", "session_b"),
            )
        )

        with self.assertLogs("vehicle_data", level="WARNING") as output:
            rows = prepare_manifest(self.data_dir, self.manifest, 42, groups)
        self.assertIn("label berbeda", "\n".join(output.output))
        self.assertIn("Duplikat bus/z-copy.png dilewati", "\n".join(output.output))
        self.assertIn("motorbike/broken.png", "\n".join(output.output))
        self.assertEqual(17, len(rows))
        linked_rows = [row for row in rows if row["group"] == "session_a"]
        self.assertEqual(3, len(linked_rows))
        self.assertEqual(1, len({row["split"] for row in linked_rows}))
        self.assertTrue((self.data_dir / "bus/z-copy.png").exists())

    def test_mixed_class_groups_cover_each_split(self):
        groups = []
        group_sizes = (
            {"bus": 6, "motorbike": 4},
            {"car": 4, "motorbike": 2},
            {"bus": 2, "car": 7, "motorbike": 3},
            {"bus": 1, "car": 10},
            {"motorbike": 9},
        )
        for group, counts in enumerate(group_sizes):
            for label, count in counts.items():
                for index in range(count):
                    name = f"{label}/{group}-{index}.png"
                    self.image(name)
                    groups.append((name, str(group)))

        rows = prepare_manifest(self.data_dir, self.manifest, 42, self.write_groups(groups))
        self.assertEqual(rows, read_manifest(self.data_dir, self.manifest))
        self.assertEqual(
            {(split, label) for split in SPLITS for label in CLASSES},
            {(row["split"], row["label"]) for row in rows},
        )

    def test_external_set_needs_one_image_per_class(self):
        self.make_images(1)
        rows = read_external_data(self.data_dir)
        self.assertEqual(set(CLASSES), {row["label"] for row in rows})
        self.assertEqual({"external"}, {row["split"] for row in rows})
        (self.data_dir / "bus/0.png").unlink()
        with self.assertRaisesRegex(ValueError, "external/bus"):
            read_external_data(self.data_dir)


if __name__ == "__main__":
    unittest.main()

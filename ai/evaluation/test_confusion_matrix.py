"""Deterministic fixture tests for confusion matrices, AP, and per-source breakdown."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
import yaml

from ai.evaluation.confusion_matrix import evaluate_split
from ai.inference.run_detection import CLASS_NAMES


class FixtureDetector:
    """Deterministic stub keyed by top-left pixel marker; never loads weights."""

    def predict(self, frame: np.ndarray) -> list[dict]:
        marker = int(frame[0, 0, 0])
        if marker == 1:
            # Exact TP on hole + low-conf candidate below 0.25 operating conf
            return [
                {
                    "class_id": 0,
                    "class_name": "hole",
                    "confidence": 0.90,
                    "xyxy": [100.0, 100.0, 200.0, 200.0],
                },
                {
                    "class_id": 0,
                    "class_name": "hole",
                    "confidence": 0.10,
                    "xyxy": [300.0, 300.0, 360.0, 360.0],
                },
            ]
        if marker == 2:
            # Class confusion: GT is stain (2), predicted as foreign_object (3)
            return [
                {
                    "class_id": 3,
                    "class_name": "foreign_object",
                    "confidence": 0.85,
                    "xyxy": [100.0, 100.0, 200.0, 200.0],
                }
            ]
        if marker == 3:
            # Background FP on a normal image + missed FN handled on marker 4
            return [
                {
                    "class_id": 1,
                    "class_name": "weave_error",
                    "confidence": 0.70,
                    "xyxy": [50.0, 50.0, 150.0, 150.0],
                }
            ]
        return []

    def provenance(self) -> dict:
        return {"model": "FIXTURE", "sha256": "0" * 64}


class ConfusionMatrixTests(unittest.TestCase):
    def _build_fixture_dataset(self, root: Path) -> Path:
        ds = root / "processed"
        for split in ("train", "val", "test"):
            (ds / "images" / split).mkdir(parents=True)
            (ds / "labels" / split).mkdir(parents=True)

        (ds / "data.yaml").write_text(
            yaml.safe_dump(
                {
                    "path": str(ds),
                    "train": "images/train",
                    "val": "images/val",
                    "test": "images/test",
                    "names": dict(enumerate(CLASS_NAMES)),
                    "nc": len(CLASS_NAMES),
                },
                sort_keys=False,
            ),
            encoding="utf-8",
        )

        # Box [100, 100, 200, 200] in 640x640 -> center (150/640, 150/640), wh (100/640, 100/640)
        norm_box = f"{150/640:.10f} {150/640:.10f} {100/640:.10f} {100/640:.10f}"
        cases = [
            ("val", "img_tp.png", 1, f"0 {norm_box}\n", "tilda_400", [0]),
            ("val", "img_confused.png", 2, f"2 {norm_box}\n", "tilda_400", [2]),
            ("val", "img_normal_fp.png", 3, "", "aitex", []),
            ("val", "img_missed_fn.png", 4, f"1 {norm_box}\n", "aitex", [1]),
            ("train", "train_dummy.png", 0, "", "aitex", []),
            ("test", "test_hole.png", 1, f"0 {norm_box}\n", "tilda_400", [0]),
        ]
        manifest_rows = []
        for split, name, marker, label_txt, source, classes in cases:
            canvas = np.zeros((640, 640, 3), dtype=np.uint8)
            canvas[0, 0, 0] = marker
            img_rel = f"images/{split}/{name}"
            lbl_rel = f"labels/{split}/{Path(name).stem}.txt"
            cv2.imwrite(str(ds / img_rel), canvas)
            (ds / lbl_rel).write_text(label_txt, encoding="utf-8")
            manifest_rows.append(
                {
                    "image": img_rel,
                    "label": lbl_rel,
                    "split": split,
                    "source": source,
                    "track": "multiclass",
                    "annotation_kind": "yolo" if classes else "normal",
                    "classes": classes,
                    "box_count": len(classes),
                }
            )
        (ds / "manifest.jsonl").write_text(
            "\n".join(json.dumps(r) for r in manifest_rows) + "\n",
            encoding="utf-8",
        )
        return ds

    def test_confusion_matrix_metrics_and_per_source_breakdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = self._build_fixture_dataset(root)
            before_files = sorted(p.relative_to(ds).as_posix() for p in ds.rglob("*"))
            out = root / "artifacts_eval"

            report = evaluate_split(
                ds,
                out,
                split="val",
                detector=FixtureDetector(),
                operating_conf=0.25,
                ap_conf=0.001,
                match_iou=0.5,
            )

            # Dataset directory must remain untouched (no .cache written)
            after_files = sorted(p.relative_to(ds).as_posix() for p in ds.rglob("*"))
            self.assertEqual(before_files, after_files)
            self.assertTrue((out / "val_metrics.json").is_file())
            self.assertTrue((out / "val_confusion_matrix.png").is_file())

            cm = np.asarray(report["overall"]["confusion_matrix"]["counts"])
            bg = len(CLASS_NAMES)
            # hole TP -> (0, 0) == 1
            self.assertEqual(cm[0, 0], 1)
            # stain confused as foreign_object -> (2, 3) == 1
            self.assertEqual(cm[2, 3], 1)
            # missed weave_error FN -> (1, bg) == 1
            self.assertEqual(cm[1, bg], 1)
            # normal image weave_error FP -> (bg, 1) == 1
            self.assertEqual(cm[bg, 1], 1)
            self.assertEqual(int(cm.sum()), 4)

            per_class = report["overall"]["per_class"]
            self.assertEqual(per_class["hole"]["tp"], 1)
            self.assertEqual(per_class["hole"]["fp"], 0)
            self.assertEqual(per_class["hole"]["precision"], 1.0)
            self.assertEqual(per_class["hole"]["recall"], 1.0)
            self.assertAlmostEqual(per_class["hole"]["ap50"], 0.995, places=6)
            self.assertIsNone(per_class["aitex_unmapped"]["ap50"])

            # Per-source breakdown separates tilda_400 and aitex accurately
            self.assertEqual(set(report["by_source"]), {"aitex", "tilda_400"})
            self.assertEqual(report["by_source"]["tilda_400"]["images"], 2)
            self.assertEqual(
                report["by_source"]["tilda_400"]["per_class"]["hole"]["tp"], 1
            )
            self.assertEqual(
                report["by_source"]["aitex"]["per_class"]["weave_error"]["fp"], 1
            )
            self.assertEqual(
                report["by_source"]["aitex"]["per_class"]["weave_error"]["fn"], 1
            )

            # Reject training split, output inside dataset, and overwriting
            with self.assertRaises(ValueError):
                evaluate_split(
                    ds, root / "bad", split="train", detector=FixtureDetector()
                )
            with self.assertRaises(ValueError):
                evaluate_split(
                    ds, ds / "inside", split="val", detector=FixtureDetector()
                )
            with self.assertRaises(FileExistsError):
                evaluate_split(ds, out, split="val", detector=FixtureDetector())


if __name__ == "__main__":
    unittest.main()

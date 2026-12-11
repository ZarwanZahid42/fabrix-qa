"""Geometry and leakage regressions using small in-memory fixtures."""

import copy
import tempfile
import unittest
from pathlib import Path

import numpy as np
from build_dataset import (
    AITEX_TILING,
    MVTEC_TAXONOMY,
    PRIORITY_CLASSES,
    ROOT,
    SOURCE_REGISTRY,
    assign_splits,
    augment,
    build,
    convert_record,
    inspect_record,
    letterbox,
    load_mask,
    mask_boxes,
    parse_mvtec_cli_overrides,
    plan_aitex_tiles,
    read_yolo,
    reconcile_tilda,
    resolve_mvtec_taxonomy,
    resolve_source_registry,
    select_detector_train,
    tile_windows,
    to_yolo,
    verify,
    verify_aitex_tiles,
    verify_row,
)
from PIL import Image


class DatasetTests(unittest.TestCase):
    def test_tile_windows_cover_full_strip_and_non_aligned_end(self):
        for width in (4096, 3796):
            windows = tile_windows(width, 256)
            cover = np.zeros(width, dtype=bool)
            for x1, y1, x2, y2 in windows:
                self.assertEqual((x2 - x1, y2 - y1), (256, 256))
                cover[x1:x2] = True
            self.assertTrue(cover.all())
            self.assertEqual(windows[-1][2], width)
            self.assertEqual(len(windows), len({tuple(w) for w in windows}))
        with self.assertRaises(ValueError):
            tile_windows(4096, 128)

    def test_aitex_tiling_clips_boundaries_and_preserves_lineage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pixels = np.zeros((256, 768, 3), np.uint8)
            mask = np.zeros((256, 768), np.uint8)
            mask[100:110, 250:260] = 255
            mask[5, 767] = 255
            pixels[mask > 0] = 255
            Image.fromarray(pixels).save(root / "image.png")
            Image.fromarray(mask).save(root / "mask.png")
            source = inspect_record(
                {
                    "source": "aitex",
                    "id": "aitex_fixture",
                    "path": str(root / "image.png"),
                    "raw": "image.png",
                    "masks": [str(root / "mask.png")],
                    "raw_label": "010",
                    "annotation_kind": "mask",
                    "class_name": "weave_error",
                    "track": "multiclass",
                    "native_split": None,
                    "split": "train",
                    "augmentations": 1,
                }
            )
            plan_aitex_tiles([source], 42)
            self.assertEqual(
                source["aitex_tiles"][0]["boxes"], [[250.0, 100.0, 256.0, 110.0]]
            )
            self.assertEqual(
                source["aitex_tiles"][1]["boxes"], [[58.0, 100.0, 68.0, 110.0]]
            )
            for kind in ("images", "labels", "masks"):
                (root / kind / "train").mkdir(parents=True)
            rows = convert_record(source, root, 42)
            for row in rows:
                self.assertEqual(row["parent_id"], source["id"])
                self.assertEqual(row["split"], "train")
                verify_row(row, root)
            verify_aitex_tiles([source], rows, root)
            self.assertEqual(len(rows), 6)
            self.assertTrue(
                any(
                    r.get("augmentation_policy") == "no_rotation_boundary_fallback"
                    for r in rows
                )
            )
            first_labels = {r["label"]: (root / r["label"]).read_bytes() for r in rows}
            repeated = convert_record(source, root, 42)
            self.assertEqual(rows, repeated)
            self.assertEqual(
                first_labels,
                {r["label"]: (root / r["label"]).read_bytes() for r in repeated},
            )

    def test_background_sampling_is_capped_deterministic_and_aitex_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            mask = np.ones((256, 1024), np.uint8) * 255
            Image.fromarray(mask).save(root / "mask.png")
            records = [
                {
                    "id": "aitex_positive",
                    "source": "aitex",
                    "split": "train",
                    "original_wh": [1024, 256],
                    "annotation_kind": "mask",
                    "masks": [str(root / "mask.png")],
                }
            ]
            records += [
                {
                    "id": f"aitex_normal{i}",
                    "source": "aitex",
                    "split": "train",
                    "original_wh": [1024, 256],
                    "annotation_kind": "normal",
                    "masks": [],
                }
                for i in range(10)
            ]
            records += [
                {
                    "id": "unknown_position",
                    "source": "aitex",
                    "annotation_kind": "classification_only",
                },
                {"id": "other_source", "source": "tilda_400"},
            ]
            reversed_records = list(reversed(copy.deepcopy(records)))
            report = plan_aitex_tiles(records, 42)
            plan_aitex_tiles(reversed_records, 42)
            self.assertEqual(
                {r["id"]: r.get("aitex_tiles") for r in records},
                {r["id"]: r.get("aitex_tiles") for r in reversed_records},
            )
            counts = report["splits"]["train"]
            self.assertLessEqual(
                counts["sampled_backgrounds"],
                counts["positive_tiles"] * AITEX_TILING["backgrounds_per_positive"],
            )
            self.assertEqual(counts["sampled_backgrounds"], 1)
            self.assertNotIn("aitex_tiles", records[-1])
            self.assertNotIn("aitex_tiles", records[-2])
            selected_normal = next(
                r
                for r in records
                if r.get("annotation_kind") == "normal" and r["aitex_tiles"]
            )
            Image.fromarray(np.zeros((256, 1024, 3), np.uint8)).save(
                root / "normal.png"
            )
            selected_normal.update(
                {
                    "path": str(root / "normal.png"),
                    "raw": "normal.png",
                    "raw_label": "000",
                    "class_name": "normal",
                    "track": "multiclass",
                    "native_split": None,
                    "augmentations": 3,
                }
            )
            selected_normal = inspect_record(selected_normal)
            for kind in ("images", "labels", "masks"):
                (root / kind / "train").mkdir(parents=True)
            backgrounds = convert_record(selected_normal, root, 42)
            self.assertEqual(len(backgrounds), 1)
            self.assertFalse(backgrounds[0]["augmented"])
            self.assertEqual(backgrounds[0]["class_name"], "normal")
            self.assertEqual((root / backgrounds[0]["label"]).read_text(), "")
            verify_row(backgrounds[0], root)

    def test_downsample_preserves_single_pixel_defect(self):
        image = np.zeros((256, 4096, 3), np.uint8)
        mask = np.zeros((256, 4096), np.uint8)
        mask[123, 123] = 1
        _, _, transformed, _ = letterbox(image, [[123, 123, 124, 124]], mask)
        self.assertTrue(transformed.any())
        self.assertEqual(set(np.unique(transformed)), {0, 1})

    def test_tilda_repair_extends_thread_and_preserves_unmasked_box(self):
        mask = np.zeros((100, 100), np.uint8)
        mask[10:80, 10:20] = 1
        boxes = [[10.0, 10.0, 20.0, 30.0], [80.0, 80.0, 90.0, 90.0]]
        repaired, classes, notes = reconcile_tilda(boxes, [1, 1], mask)
        self.assertEqual(repaired[0], [10.0, 10.0, 20.0, 80.0])
        self.assertEqual(repaired[1], boxes[1])
        self.assertEqual(classes, [1, 1])
        self.assertEqual(notes["retained_boxes_without_mask_overlap"], 1)

    def test_default_dataset_directory_is_inside_ai(self):
        self.assertEqual(ROOT.name, "datasets")
        self.assertEqual(ROOT.parent.name, "ai")

    def test_submillipixel_export_rounding_is_clipped(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rounded.txt"
            path.write_text("1 0.2499995 0.25 0.5 0.5\n")
            boxes, _ = read_yolo(path, 768, 512)
        self.assertEqual(boxes[0][0], 0)

    def test_letterbox_box_roundtrip(self):
        image = np.zeros((256, 4096, 3), np.uint8)
        result, boxes, _, transform = letterbox(image, [[64, 32, 128, 96]])
        self.assertEqual(result.shape, (640, 640, 3))
        self.assertEqual(transform["pad_lt"], [0, 300])
        np.testing.assert_allclose(boxes, [[10, 305, 20, 315]])
        with tempfile.TemporaryDirectory() as directory:
            label = Path(directory) / "label.txt"
            label.write_text(to_yolo(boxes, [2]))
            decoded, classes = read_yolo(label, 640, 640)
        np.testing.assert_allclose(decoded, boxes)
        self.assertEqual(classes, [2])

    def test_union_masks_ignores_alpha_and_keeps_tiny_component(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for i, (y, x) in enumerate(((1, 1), (7, 7))):
                pixels = np.zeros((10, 10, 2), np.uint8)
                pixels[:, :, 1] = 255
                pixels[y, x, 0] = 255
                path = Path(directory) / f"mask{i}.png"
                Image.fromarray(pixels, mode="LA").save(path)
                paths.append(str(path))
            mask = load_mask(paths, (10, 10))
        self.assertEqual(int(mask.sum()), 2)
        self.assertEqual(mask_boxes(mask), [[1.0, 1.0, 2.0, 2.0], [7.0, 7.0, 8.0, 8.0]])

    def test_duplicates_stay_together_and_split_is_order_independent(self):
        rows = [
            {
                "source": "sample",
                "class_name": "hole",
                "pixel_sha256": str(i),
                "raw": str(i),
            }
            for i in range(20)
        ]
        rows.append(dict(rows[0]))
        reversed_rows = [dict(r) for r in reversed(rows)]
        report = assign_splits(rows, 42)
        assign_splits(reversed_rows, 42)
        self.assertEqual(report["duplicate_extra_images"], 1)
        self.assertEqual(rows[0]["split"], rows[-1]["split"])
        self.assertEqual(
            {r["raw"]: r["split"] for r in rows},
            {r["raw"]: r["split"] for r in reversed_rows},
        )
        self.assertEqual({r["split"] for r in rows}, {"train", "val", "test"})

    def test_augmentation_is_seeded_and_keeps_mask_aligned(self):
        image = np.zeros((640, 640, 3), np.uint8)
        image[100:200, 100:200] = 255
        mask = np.zeros((640, 640), np.uint8)
        mask[100:200, 100:200] = 1
        first = augment(image, [[100, 100, 200, 200]], [0], mask, 7)
        second = augment(image, [[100, 100, 200, 200]], [0], mask, 7)
        np.testing.assert_array_equal(first[0], second[0])
        np.testing.assert_allclose(first[1], second[1])
        xs, ys = np.where(first[3] > 0)[1], np.where(first[3] > 0)[0]
        x1, y1, x2, y2 = first[1][0]
        self.assertGreaterEqual(xs.min(), np.floor(x1) - 1)
        self.assertGreaterEqual(ys.min(), np.floor(y1) - 1)
        self.assertLessEqual(xs.max(), np.ceil(x2) + 1)
        self.assertLessEqual(ys.max(), np.ceil(y2) + 1)

    def test_invalid_yolo_rejected_and_normal_label_empty(self):
        self.assertEqual(to_yolo([], []), "")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.txt"
            path.write_text("0 0.1 0.1 1 1\n")
            with self.assertRaises(ValueError):
                read_yolo(path, 640, 640)

    def _write_minimal_raw_tree(self, raw: Path) -> None:
        """Create a minimal 5-source fixture tree covering MVTec subtypes."""
        rng = np.random.default_rng(1234)
        # 1. rmshashi (3 hole samples so train/val/test all get >=1 positive)
        for i in range(3):
            p = raw / "rmshashi_fabric_defect/Data Set/hole" / f"h{i}.jpg"
            p.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(rng.integers(0, 255, (64, 64, 3), dtype=np.uint8)).save(p)

        # 2. aitex (3 localized defective strips)
        (raw / "aitex/Defect_images").mkdir(parents=True, exist_ok=True)
        (raw / "aitex/Mask_images").mkdir(parents=True, exist_ok=True)
        (raw / "aitex/NODefect_images").mkdir(parents=True, exist_ok=True)
        for i in range(3):
            stem = f"{i:04d}_010_01"
            Image.fromarray(rng.integers(0, 255, (256, 256, 3), dtype=np.uint8)).save(
                raw / "aitex/Defect_images" / f"{stem}.png"
            )
            m = np.zeros((256, 256), dtype=np.uint8)
            m[20:40, 20:40] = 255
            Image.fromarray(m).save(raw / "aitex/Mask_images" / f"{stem}_mask.png")

        # 3. tilda_400
        for sub in ("images", "labels", "masks"):
            (raw / "tilda_400" / sub).mkdir(parents=True, exist_ok=True)
        Image.fromarray(rng.integers(0, 255, (64, 64, 3), dtype=np.uint8)).save(
            raw / "tilda_400/images/t0.tif"
        )
        (raw / "tilda_400/labels/t0.txt").write_text("2 0.5 0.5 0.25 0.25\n")
        tm = np.zeros((64, 64), dtype=np.uint8)
        tm[24:40, 24:40] = 255
        Image.fromarray(tm).save(raw / "tilda_400/masks/t0.png")

        # 4. zju_leaper (3 defective + 1 normal so anomaly train/val/test have positives)
        (raw / "zju_leaper/Images").mkdir(parents=True, exist_ok=True)
        (raw / "zju_leaper/Annotations/xmls").mkdir(parents=True, exist_ok=True)
        (raw / "zju_leaper/Annotations/masks").mkdir(parents=True, exist_ok=True)
        (raw / "zju_leaper/ImageSets").mkdir(parents=True, exist_ok=True)
        (raw / "zju_leaper/ImageSets/total.json").write_text('{"g": {"train": ["z0"]}}')
        for i, flag in enumerate(("1", "1", "1", "0")):
            stem = f"z{i}"
            Image.fromarray(rng.integers(0, 255, (64, 64, 3), dtype=np.uint8)).save(
                raw / "zju_leaper/Images" / f"{stem}.jpg"
            )
            mask_xml = ""
            if flag == "1":
                zm = np.zeros((64, 64), dtype=np.uint8)
                zm[10:20, 10:20] = 255
                Image.fromarray(zm).save(
                    raw / "zju_leaper/Annotations/masks" / f"{stem}.png"
                )
                mask_xml = f"<mask_filename>{stem}.png</mask_filename>"
            (raw / "zju_leaper/Annotations/xmls" / f"{stem}.xml").write_text(
                f"<annotation><filename>{stem}.jpg</filename>"
                f"<defective>{flag}</defective>{mask_xml}</annotation>"
            )

        # 5. mvtec_ad carpet & grid across mapped and configurable subtypes
        mvtec_cases = [
            ("carpet", "train", "good"),
            ("carpet", "test", "thread"),
            ("carpet", "test", "hole"),
            ("carpet", "test", "metal_contamination"),
            ("carpet", "test", "color"),
            ("carpet", "test", "cut"),
            ("grid", "test", "thread"),
            ("grid", "test", "glue"),
            ("grid", "test", "metal_contamination"),
            ("grid", "test", "bent"),
            ("grid", "test", "broken"),
        ]
        for idx, (cat, sp, sub) in enumerate(mvtec_cases):
            img_path = raw / "mvtec_ad" / cat / sp / sub / f"m{idx}.png"
            img_path.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(rng.integers(0, 255, (64, 64, 3), dtype=np.uint8)).save(
                img_path
            )
            if sub != "good":
                mask_path = (
                    raw / "mvtec_ad" / cat / "ground_truth" / sub / f"m{idx}_mask.png"
                )
                mask_path.parent.mkdir(parents=True, exist_ok=True)
                mm = np.zeros((64, 64), dtype=np.uint8)
                mm[12:28, 12:28] = 255
                Image.fromarray(mm).save(mask_path)

    def test_mvtec_taxonomy_maps_subtypes_and_configures_cut_bent_broken(self):
        import json

        self.assertEqual(
            MVTEC_TAXONOMY,
            {
                "good": "normal",
                "thread": "weave_error",
                "hole": "hole",
                "metal_contamination": "foreign_object",
                "glue": "foreign_object",
                "color": "stain",
                "cut": None,
                "bent": None,
                "broken": None,
            },
        )
        with self.assertRaises(ValueError):
            resolve_mvtec_taxonomy({"unknown_subtype": "hole"})
        with self.assertRaises(ValueError):
            resolve_mvtec_taxonomy({"cut": "not_a_class"})
        self.assertEqual(
            parse_mvtec_cli_overrides(["cut=edge_damage", "bent=exclude"]),
            {"cut": "edge_damage", "bent": None},
        )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "raw"
            out_default = root / "processed_default"
            out_custom = root / "processed_custom"
            self._write_minimal_raw_tree(raw)

            build(raw, out_default, seed=42, workers=2)
            verify(out_default, workers=2)

            src_rows = [
                json.loads(line)
                for line in (out_default / "source-manifest.jsonl")
                .read_text()
                .splitlines()
            ]
            out_rows = [
                json.loads(line)
                for line in (out_default / "manifest.jsonl").read_text().splitlines()
            ]
            mvtec_src = {
                r["raw_label"]: r for r in src_rows if r["source"] == "mvtec_ad"
            }
            self.assertEqual(mvtec_src["carpet/thread"]["class_name"], "weave_error")
            self.assertEqual(mvtec_src["grid/thread"]["class_name"], "weave_error")
            self.assertEqual(mvtec_src["carpet/hole"]["class_name"], "hole")
            self.assertEqual(
                mvtec_src["carpet/metal_contamination"]["class_name"], "foreign_object"
            )
            self.assertEqual(mvtec_src["grid/glue"]["class_name"], "foreign_object")
            self.assertEqual(mvtec_src["carpet/color"]["class_name"], "stain")

            # cut, bent, broken stay in source-manifest with raw_label, excluded from detector
            for excluded_sub in ("carpet/cut", "grid/bent", "grid/broken"):
                self.assertTrue(mvtec_src[excluded_sub]["detector_excluded"])
                self.assertNotIn(
                    excluded_sub,
                    {r["raw_label"] for r in out_rows if r["source"] == "mvtec_ad"},
                )

            # Configurable override includes cut/bent/broken in detector outputs
            build(
                raw,
                out_custom,
                seed=42,
                workers=2,
                mvtec_overrides={
                    "cut": "edge_damage",
                    "bent": "weave_error",
                    "broken": "weave_error",
                },
            )
            verify(out_custom, workers=2)
            custom_out_by_raw = {
                r["raw_label"]: r["class_name"]
                for r in (
                    json.loads(line)
                    for line in (out_custom / "manifest.jsonl").read_text().splitlines()
                )
                if r["source"] == "mvtec_ad" and not r["augmented"]
            }
            self.assertEqual(custom_out_by_raw["carpet/cut"], "edge_damage")
            self.assertEqual(custom_out_by_raw["grid/bent"], "weave_error")
            self.assertEqual(custom_out_by_raw["grid/broken"], "weave_error")

    def test_config_driven_source_registry_adds_new_sources_without_core_edits(self):
        import json

        with self.assertRaises(ValueError):
            resolve_source_registry({"bad": {"enabled": True, "adapter": "invented"}})

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "raw"
            out = root / "processed_ext"
            self._write_minimal_raw_tree(raw)

            rng = np.random.default_rng(77)
            # Declarative folder_classes dataset (e.g. stains -> stain, defect-free -> normal)
            for sub, name in (("stains", "s0.png"), ("defect-free", "n0.png")):
                p = raw / "custom_folder_stain" / sub / name
                p.parent.mkdir(parents=True, exist_ok=True)
                Image.fromarray(rng.integers(0, 255, (64, 64, 3), dtype=np.uint8)).save(
                    p
                )

            # Declarative maskless yolo_boxes dataset
            (raw / "custom_yolo_stain/images").mkdir(parents=True, exist_ok=True)
            (raw / "custom_yolo_stain/labels").mkdir(parents=True, exist_ok=True)
            Image.fromarray(rng.integers(0, 255, (64, 64, 3), dtype=np.uint8)).save(
                raw / "custom_yolo_stain/images/y0.jpg"
            )
            (raw / "custom_yolo_stain/labels/y0.txt").write_text(
                "0 0.5 0.5 0.25 0.25\n"
            )

            extended_registry = {
                **SOURCE_REGISTRY,
                "custom_folder_stain": {
                    "enabled": True,
                    "folder": "custom_folder_stain",
                    "adapter": "folder_classes",
                    "track": "multiclass",
                    "root_subdir": ".",
                    "extensions": (".png",),
                    "positive_annotation_kind": "classification_only",
                    "folder_map": {"stains": "stain", "defect-free": "normal"},
                },
                "custom_yolo_stain": {
                    "enabled": True,
                    "folder": "custom_yolo_stain",
                    "adapter": "yolo_boxes",
                    "track": "multiclass",
                    "images_subdir": "images",
                    "labels_subdir": "labels",
                    "masks_subdir": None,
                    "extensions": (".jpg",),
                    "class_id_map": {0: "stain"},
                    "unmapped_bucket": None,
                    "reconcile_masks": False,
                },
            }

            build(raw, out, seed=42, workers=2, source_registry=extended_registry)
            verify(out, workers=2)
            rows = [
                json.loads(line)
                for line in (out / "manifest.jsonl").read_text().splitlines()
            ]
            by_src = {r["source"] for r in rows}
            self.assertIn("custom_folder_stain", by_src)
            self.assertIn("custom_yolo_stain", by_src)

    def test_weak_rmshashi_excluded_from_detector_and_class_balance_cap_enforced(self):
        import json
        import yaml

        self.assertEqual(
            PRIORITY_CLASSES, ("hole", "stain", "weave_error", "pattern_break")
        )

        # Unit test class-balance cap + weak exclusion directly on synthetic rows
        rows = []
        # 2 localized hole (priority anchor = 2), 10 weave_error, 8 foreign_object, 4 weak rmshashi
        for i in range(2):
            rows.append(
                {
                    "image": f"images/train/hole_{i}.jpg",
                    "source": "tilda_400",
                    "track": "multiclass",
                    "split": "train",
                    "annotation_kind": "yolo",
                    "classes": [0],
                    "augmented": False,
                }
            )
        for i in range(10):
            rows.append(
                {
                    "image": f"images/train/weave_{i}.jpg",
                    "source": "aitex",
                    "track": "multiclass",
                    "split": "train",
                    "annotation_kind": "mask",
                    "classes": [1],
                    "augmented": i >= 4,
                }
            )
        for i in range(8):
            rows.append(
                {
                    "image": f"images/train/foreign_{i}.jpg",
                    "source": "mvtec_ad",
                    "track": "multiclass",
                    "split": "train",
                    "annotation_kind": "mask",
                    "classes": [3],
                    "augmented": i >= 3,
                }
            )
        for i in range(4):
            rows.append(
                {
                    "image": f"images/train/rmshashi_{i}.jpg",
                    "source": "rmshashi_fabric_defect",
                    "track": "multiclass",
                    "split": "train",
                    "annotation_kind": "weak_full_image",
                    "classes": [0],
                    "augmented": False,
                }
            )

        selected, summary = select_detector_train(
            rows, seed=42, max_class_multiple=1.5
        )
        # Smallest populated priority class is hole=2 -> cap = ceil(2 * 1.5) = 3
        self.assertEqual(summary["anchor_priority_class"], "hole")
        self.assertEqual(summary["anchor_priority_count"], 2)
        self.assertEqual(summary["cap_per_class"], 3)
        self.assertEqual(summary["weak_full_image_excluded"], 4)
        self.assertIn("pattern_break", summary["empty_priority_classes"])
        self.assertTrue(
            all(r["annotation_kind"] != "weak_full_image" for r in selected)
        )
        for count in summary["selected_class_image_counts"].values():
            self.assertLessEqual(count, 3)
        # Originals must be preferred over augmented copies when capping weave_error
        kept_weave = [r for r in selected if r["classes"] == [1]]
        self.assertEqual(len(kept_weave), 3)
        self.assertTrue(all(not r["augmented"] for r in kept_weave))

        # End-to-end build check: data.yaml points to detector_train.txt (no rmshashi),
        # while classification_train.jsonl retains rmshashi weak rows.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw, out = root / "raw", root / "processed"
            self._write_minimal_raw_tree(raw)
            build(raw, out, seed=42, workers=2, max_class_multiple=1.5)
            verify(out, workers=2)

            cfg = yaml.safe_load((out / "data.yaml").read_text(encoding="utf-8"))
            self.assertEqual(cfg["train"], "detector_train.txt")
            det_list = (out / "detector_train.txt").read_text(encoding="utf-8")
            self.assertNotIn("rmshashi_fabric_defect", det_list)
            real_list = (out / "real_train.txt").read_text(encoding="utf-8")
            self.assertNotIn("rmshashi_fabric_defect", real_list)
            cls_rows = [
                json.loads(line)
                for line in (out / "classification_train.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            self.assertTrue(
                any(r["source"] == "rmshashi_fabric_defect" for r in cls_rows)
            )


if __name__ == "__main__":
    unittest.main()

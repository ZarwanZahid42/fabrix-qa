"""Offline per-class and per-source confusion matrix and AP evaluator.

Reads a processed dataset and manifest.jsonl without writing cache files into
the dataset directory. Validation is the default split; test requires explicit
opt-in and must never be used for hyperparameter or data tuning.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

for _env_key, _cache_subdir in (
    ("YOLO_CONFIG_DIR", "ultralytics"),
    ("MPLCONFIGDIR", "matplotlib"),
):
    if _env_key not in os.environ:
        _cache_dir = ROOT / "artifacts/toolcache" / _cache_subdir
        _cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ[_env_key] = str(_cache_dir)

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml

from ai.inference.run_detection import (
    CLASS_NAMES,
    DEFAULT_WEIGHTS,
    FabricDetector,
)

IOU_THRESHOLDS = tuple(round(0.50 + 0.05 * i, 2) for i in range(10))


def box_iou_matrix(boxes_a: np.ndarray, boxes_b: np.ndarray) -> np.ndarray:
    """Compute pairwise IoU for (N, 4) and (M, 4) XYXY arrays."""
    if len(boxes_a) == 0 or len(boxes_b) == 0:
        return np.zeros((len(boxes_a), len(boxes_b)), dtype=np.float64)
    lt = np.maximum(boxes_a[:, None, :2], boxes_b[None, :, :2])
    rb = np.minimum(boxes_a[:, None, 2:], boxes_b[None, :, 2:])
    wh = np.clip(rb - lt, 0.0, None)
    inter = wh[:, :, 0] * wh[:, :, 1]
    area_a = (boxes_a[:, 2] - boxes_a[:, 0]) * (boxes_a[:, 3] - boxes_a[:, 1])
    area_b = (boxes_b[:, 2] - boxes_b[:, 0]) * (boxes_b[:, 3] - boxes_b[:, 1])
    union = area_a[:, None] + area_b[None, :] - inter
    return np.where(union > 0.0, inter / union, 0.0)


def compute_ap(recalls: np.ndarray, precisions: np.ndarray) -> float:
    """Compute Ultralytics-compatible 101-point trapezoid Average Precision."""
    end_rec = float(recalls[-1]) if len(recalls) else 1.0
    mrec = np.concatenate(([0.0], recalls, [end_rec], [1.0]))
    mpre = np.concatenate(([1.0], precisions, [0.0], [0.0]))
    mpre = np.flip(np.maximum.accumulate(np.flip(mpre)))
    grid = np.linspace(0.0, 1.0, 101)
    return float(np.trapezoid(np.interp(grid, mrec, mpre), grid))


def read_yolo_pixels(
    label_path: Path, width: int, height: int, num_classes: int
) -> list[dict[str, Any]]:
    """Parse normalized YOLO labels into pixel-space XYXY ground-truth dicts."""
    if not label_path.is_file():
        raise FileNotFoundError(f"Missing YOLO label file: {label_path}")
    items: list[dict[str, Any]] = []
    for line_no, raw_line in enumerate(
        label_path.read_text(encoding="utf-8").splitlines(), 1
    ):
        if not raw_line.strip():
            continue
        parts = raw_line.split()
        if len(parts) != 5:
            raise ValueError(f"Malformed YOLO label at {label_path}:{line_no}")
        cls_f, cx, cy, bw, bh = map(float, parts)
        if not all(math.isfinite(v) for v in (cls_f, cx, cy, bw, bh)):
            raise ValueError(f"Non-finite YOLO label at {label_path}:{line_no}")
        if cls_f != int(cls_f) or not 0 <= int(cls_f) < num_classes:
            raise ValueError(f"Invalid class ID at {label_path}:{line_no}")
        x1 = max(0.0, (cx - bw / 2.0) * width)
        y1 = max(0.0, (cy - bh / 2.0) * height)
        x2 = min(float(width), (cx + bw / 2.0) * width)
        y2 = min(float(height), (cy + bh / 2.0) * height)
        if not (x1 < x2 and y1 < y2):
            raise ValueError(f"Degenerate box at {label_path}:{line_no}")
        items.append({"class_id": int(cls_f), "xyxy": [x1, y1, x2, y2]})
    return items


def resolve_split_samples(
    dataset_dir: Path, split: str
) -> tuple[list[str], list[dict]]:
    """Resolve split images, labels, and source provenance from data.yaml + manifest."""
    yaml_path = dataset_dir / "data.yaml"
    manifest_path = dataset_dir / "manifest.jsonl"
    if not yaml_path.is_file() or not manifest_path.is_file():
        raise FileNotFoundError(
            f"Expected data.yaml and manifest.jsonl in {dataset_dir}"
        )
    cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    raw_names = cfg.get("names")
    if isinstance(raw_names, dict):
        names = [raw_names[i] for i in range(len(raw_names))]
    elif isinstance(raw_names, list):
        names = list(raw_names)
    else:
        raise TypeError(f"Invalid names mapping in {yaml_path}")
    if tuple(names) != CLASS_NAMES:
        raise ValueError(f"Dataset taxonomy mismatch: {names} != {list(CLASS_NAMES)}")

    manifest_by_image: dict[str, dict[str, Any]] = {}
    with manifest_path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            if (
                row.get("track") == "multiclass"
                and row.get("annotation_kind") != "classification_only"
            ):
                manifest_by_image[row["image"]] = row

    entry = cfg.get(split)
    if not entry:
        raise ValueError(f"Split '{split}' is not defined in {yaml_path}")
    entry_path = (dataset_dir / str(entry).removeprefix("./")).resolve()
    if dataset_dir.resolve() not in (entry_path, *entry_path.parents):
        raise ValueError(f"Split path escapes dataset root: {entry_path}")

    suffixes = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
    if entry_path.is_file() and entry_path.suffix.lower() == ".txt":
        image_paths = []
        for raw_item in entry_path.read_text(encoding="utf-8").splitlines():
            cleaned = raw_item.strip()
            if not cleaned:
                continue
            candidate = (entry_path.parent / cleaned.removeprefix("./")).resolve()
            if (
                dataset_dir.resolve() not in candidate.parents
                or not candidate.is_file()
            ):
                raise FileNotFoundError(f"Invalid split list entry: {cleaned}")
            image_paths.append(candidate)
    elif entry_path.is_dir():
        image_paths = sorted(
            p
            for p in entry_path.rglob("*")
            if p.is_file() and p.suffix.lower() in suffixes
        )
    else:
        raise FileNotFoundError(f"Split target does not exist: {entry_path}")

    if not image_paths:
        raise ValueError(f"Split '{split}' contains zero images")

    samples: list[dict[str, Any]] = []
    for image_path in image_paths:
        rel_image = image_path.relative_to(dataset_dir.resolve()).as_posix()
        row = manifest_by_image.get(rel_image)
        if row is None:
            raise KeyError(f"Image missing from semantic manifest.jsonl: {rel_image}")
        if row.get("split") != split:
            raise ValueError(
                f"Manifest split mismatch for {rel_image}: {row.get('split')} != {split}"
            )
        label_path = (dataset_dir / row["label"]).resolve()
        samples.append(
            {
                "image_rel": rel_image,
                "image_path": image_path,
                "label_path": label_path,
                "source": str(row["source"]),
                "raw": row.get("raw"),
            }
        )
    return names, samples


def score_subset(
    samples: list[dict[str, Any]],
    class_names: list[str],
    *,
    operating_conf: float,
    match_iou: float,
) -> dict[str, Any]:
    """Compute confusion matrix, operating-point P/R/F1, AP50, and AP50-95."""
    num_classes = len(class_names)
    bg_idx = num_classes
    matrix = np.zeros((num_classes + 1, num_classes + 1), dtype=int)

    for sample in samples:
        gts = sample["gt"]
        preds = [p for p in sample["predictions"] if p["confidence"] >= operating_conf]
        preds.sort(key=lambda item: item["confidence"], reverse=True)
        gt_boxes = (
            np.asarray([g["xyxy"] for g in gts], dtype=np.float64)
            if gts
            else np.zeros((0, 4), dtype=np.float64)
        )
        pred_boxes = (
            np.asarray([p["xyxy"] for p in preds], dtype=np.float64)
            if preds
            else np.zeros((0, 4), dtype=np.float64)
        )
        ious = box_iou_matrix(gt_boxes, pred_boxes)
        candidates: list[tuple[float, float, int, int]] = []
        for gi in range(len(gts)):
            for pj in range(len(preds)):
                if ious[gi, pj] >= match_iou:
                    candidates.append(
                        (
                            float(ious[gi, pj]),
                            float(preds[pj]["confidence"]),
                            gi,
                            pj,
                        )
                    )
        # Prioritize exact-class hits at equal/valid IoU, then IoU and confidence.
        candidates.sort(
            key=lambda item: (
                gts[item[2]]["class_id"] == preds[item[3]]["class_id"],
                item[0],
                item[1],
            ),
            reverse=True,
        )
        matched_gt: set[int] = set()
        matched_pred: set[int] = set()
        for _, _, gi, pj in candidates:
            if gi not in matched_gt and pj not in matched_pred:
                matched_gt.add(gi)
                matched_pred.add(pj)
                matrix[gts[gi]["class_id"], preds[pj]["class_id"]] += 1
        for gi, g in enumerate(gts):
            if gi not in matched_gt:
                matrix[g["class_id"], bg_idx] += 1
        for pj, p in enumerate(preds):
            if pj not in matched_pred:
                matrix[bg_idx, p["class_id"]] += 1

    per_class: dict[str, Any] = {}
    ap50_values: list[float] = []
    ap50_95_values: list[float] = []
    precisions_macro: list[float] = []
    recalls_macro: list[float] = []
    f1_macro: list[float] = []

    for cls_id, cls_name in enumerate(class_names):
        gt_images = sum(any(g["class_id"] == cls_id for g in s["gt"]) for s in samples)
        gt_total = sum(
            sum(1 for g in s["gt"] if g["class_id"] == cls_id) for s in samples
        )

        # Operating-point class-specific matching (conf >= operating_conf, IoU >= match_iou)
        tp_op = 0
        fp_op = 0
        for s in samples:
            cls_gts = [g["xyxy"] for g in s["gt"] if g["class_id"] == cls_id]
            cls_preds = sorted(
                (
                    p
                    for p in s["predictions"]
                    if p["class_id"] == cls_id and p["confidence"] >= operating_conf
                ),
                key=lambda item: item["confidence"],
                reverse=True,
            )
            ious = box_iou_matrix(
                (
                    np.asarray([p["xyxy"] for p in cls_preds], dtype=np.float64)
                    if cls_preds
                    else np.zeros((0, 4), dtype=np.float64)
                ),
                (
                    np.asarray(cls_gts, dtype=np.float64)
                    if cls_gts
                    else np.zeros((0, 4), dtype=np.float64)
                ),
            )
            taken_gt: set[int] = set()
            for pi in range(len(cls_preds)):
                best_gi = -1
                best_iou = match_iou
                for gi in range(len(cls_gts)):
                    if gi not in taken_gt and ious[pi, gi] >= best_iou:
                        best_iou = float(ious[pi, gi])
                        best_gi = gi
                if best_gi >= 0:
                    taken_gt.add(best_gi)
                    tp_op += 1
                else:
                    fp_op += 1
        fn_op = gt_total - tp_op
        pred_op = tp_op + fp_op

        if gt_total == 0 and pred_op == 0:
            per_class[cls_name] = {
                "class_id": cls_id,
                "images_with_gt": 0,
                "gt_boxes": 0,
                "pred_boxes": 0,
                "tp": 0,
                "fp": 0,
                "fn": 0,
                "precision": None,
                "recall": None,
                "f1": None,
                "ap50": None,
                "ap50_95": None,
            }
            continue

        precision = tp_op / pred_op if pred_op > 0 else 0.0
        recall = tp_op / gt_total if gt_total > 0 else None
        f1 = (
            (2.0 * precision * recall / (precision + recall))
            if (recall is not None and (precision + recall) > 0.0)
            else (0.0 if recall is not None else None)
        )

        # Full PR-curve AP across all predictions for this class
        ap50: float | None = None
        ap50_95: float | None = None
        if gt_total > 0:
            flat_preds: list[tuple[float, int, list[float]]] = []
            gt_by_sample: dict[int, np.ndarray] = {}
            for s_idx, s in enumerate(samples):
                c_gts = [g["xyxy"] for g in s["gt"] if g["class_id"] == cls_id]
                gt_by_sample[s_idx] = (
                    np.asarray(c_gts, dtype=np.float64)
                    if c_gts
                    else np.zeros((0, 4), dtype=np.float64)
                )
                for p in s["predictions"]:
                    if p["class_id"] == cls_id:
                        flat_preds.append((float(p["confidence"]), s_idx, p["xyxy"]))
            flat_preds.sort(key=lambda item: item[0], reverse=True)

            aps_by_thr: list[float] = []
            for thr in IOU_THRESHOLDS:
                if not flat_preds:
                    aps_by_thr.append(0.0)
                    continue
                matched_per_img = {
                    s_idx: np.zeros(len(arr), dtype=bool)
                    for s_idx, arr in gt_by_sample.items()
                }
                tps = np.zeros(len(flat_preds), dtype=np.float64)
                fps = np.zeros(len(flat_preds), dtype=np.float64)
                for p_i, (_, s_idx, p_box) in enumerate(flat_preds):
                    g_arr = gt_by_sample[s_idx]
                    if len(g_arr) == 0:
                        fps[p_i] = 1.0
                        continue
                    ious_1d = box_iou_matrix(
                        np.asarray([p_box], dtype=np.float64), g_arr
                    )[0]
                    order = np.argsort(-ious_1d)
                    hit = -1
                    for gi in order:
                        if ious_1d[gi] < thr:
                            break
                        if not matched_per_img[s_idx][gi]:
                            hit = int(gi)
                            break
                    if hit >= 0:
                        matched_per_img[s_idx][hit] = True
                        tps[p_i] = 1.0
                    else:
                        fps[p_i] = 1.0
                cum_tp = np.cumsum(tps)
                cum_fp = np.cumsum(fps)
                rec_curve = cum_tp / gt_total
                prec_curve = cum_tp / np.maximum(cum_tp + cum_fp, 1e-12)
                aps_by_thr.append(compute_ap(rec_curve, prec_curve))
            ap50 = aps_by_thr[0]
            ap50_95 = float(np.mean(aps_by_thr))
            ap50_values.append(ap50)
            ap50_95_values.append(ap50_95)
            precisions_macro.append(precision)
            recalls_macro.append(float(recall))
            f1_macro.append(float(f1))

        per_class[cls_name] = {
            "class_id": cls_id,
            "images_with_gt": gt_images,
            "gt_boxes": gt_total,
            "pred_boxes": pred_op,
            "tp": tp_op,
            "fp": fp_op,
            "fn": fn_op,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "ap50": ap50,
            "ap50_95": ap50_95,
        }

    labels = [*class_names, "background"]
    return {
        "images": len(samples),
        "gt_boxes": int(sum(len(s["gt"]) for s in samples)),
        "pred_boxes_at_operating_conf": int(
            sum(
                sum(1 for p in s["predictions"] if p["confidence"] >= operating_conf)
                for s in samples
            )
        ),
        "confusion_matrix": {
            "axes": {"rows": "ground_truth", "cols": "predicted"},
            "labels": labels,
            "counts": matrix.tolist(),
        },
        "macro": {
            "populated_gt_classes": len(ap50_values),
            "precision": float(np.mean(precisions_macro)) if precisions_macro else None,
            "recall": float(np.mean(recalls_macro)) if recalls_macro else None,
            "f1": float(np.mean(f1_macro)) if f1_macro else None,
            "map50": float(np.mean(ap50_values)) if ap50_values else None,
            "map50_95": float(np.mean(ap50_95_values)) if ap50_95_values else None,
        },
        "per_class": per_class,
    }


def render_confusion_matrix_png(
    matrix: np.ndarray,
    labels: list[str],
    output_path: Path,
    *,
    title: str,
) -> None:
    """Save a readable counts + row-percentage confusion matrix PNG."""
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing plot: {output_path}")
    row_sums = matrix.sum(axis=1, keepdims=True)
    normalized = np.divide(
        matrix.astype(np.float64),
        row_sums,
        out=np.zeros_like(matrix, dtype=np.float64),
        where=row_sums > 0,
    )
    fig, ax = plt.subplots(figsize=(11, 9), dpi=160)
    im = ax.imshow(normalized, cmap="Blues", vmin=0.0, vmax=1.0)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="Row-normalized share")
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=40, ha="right", fontsize=8)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel("Predicted Class", fontsize=10)
    ax.set_ylabel("Ground Truth Class", fontsize=10)
    ax.set_title(title, fontsize=11, pad=12)

    for r in range(matrix.shape[0]):
        for c in range(matrix.shape[1]):
            count = int(matrix[r, c])
            if count == 0:
                text = "0"
            elif row_sums[r, 0] > 0:
                text = f"{count}\n({normalized[r, c] * 100:.0f}%)"
            else:
                text = str(count)
            color = "white" if normalized[r, c] > 0.55 else "#1a1a1a"
            ax.text(c, r, text, ha="center", va="center", fontsize=7, color=color)

    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, format="png")
    plt.close(fig)


def evaluate_split(
    dataset_dir: Path,
    output_dir: Path,
    *,
    split: str = "val",
    detector: Any | None = None,
    weights: Path = DEFAULT_WEIGHTS,
    device: str = "cpu",
    operating_conf: float = 0.25,
    ap_conf: float = 0.001,
    nms_iou: float = 0.7,
    match_iou: float = 0.5,
) -> dict[str, Any]:
    """Run detector on one split and write JSON + PNG artifacts outside dataset_dir."""
    if split not in ("val", "test"):
        raise ValueError("Only 'val' and explicit 'test' splits may be evaluated")
    if not (0.0 < ap_conf <= operating_conf <= 1.0):
        raise ValueError("Require 0 < ap_conf <= operating_conf <= 1")
    if not (0.0 < match_iou <= 1.0):
        raise ValueError("Require match_iou in (0, 1]")

    dataset_dir = dataset_dir.resolve()
    output_dir = output_dir.resolve()
    if (
        dataset_dir == output_dir
        or dataset_dir in output_dir.parents
        or output_dir in dataset_dir.parents
    ):
        raise ValueError("Output directory must be disjoint from dataset directory")

    json_path = output_dir / f"{split}_metrics.json"
    png_path = output_dir / f"{split}_confusion_matrix.png"
    if json_path.exists() or png_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing evaluation in {output_dir}"
        )

    class_names, samples = resolve_split_samples(dataset_dir, split)
    if detector is None:
        detector = FabricDetector(
            weights=weights, device=device, confidence=ap_conf, iou=nms_iou
        )

    evaluated: list[dict[str, Any]] = []
    by_source_samples: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in samples:
        frame = cv2.imread(str(item["image_path"]))
        if frame is None:
            raise ValueError(f"Failed to decode image: {item['image_path']}")
        height, width = frame.shape[:2]
        gts = read_yolo_pixels(item["label_path"], width, height, len(class_names))
        preds = detector.predict(frame)
        enriched = {
            **item,
            "width": width,
            "height": height,
            "gt": gts,
            "predictions": preds,
        }
        evaluated.append(enriched)
        by_source_samples[item["source"]].append(enriched)

    overall = score_subset(
        evaluated, class_names, operating_conf=operating_conf, match_iou=match_iou
    )
    by_source = {
        source: score_subset(
            subset, class_names, operating_conf=operating_conf, match_iou=match_iou
        )
        for source, subset in sorted(by_source_samples.items())
    }

    manifest_sha = hashlib.sha256(
        (dataset_dir / "manifest.jsonl").read_bytes()
    ).hexdigest()
    prov = detector.provenance() if hasattr(detector, "provenance") else {}
    model_sha = prov.get("sha256", "fixture")

    report = {
        "split": split,
        "split_usage_policy": (
            "validation_analysis"
            if split == "val"
            else "final_reporting_only_never_tune_on_test"
        ),
        "dataset_dir": str(dataset_dir),
        "manifest_sha256": manifest_sha,
        "detector_provenance": prov,
        "settings": {
            "operating_conf": operating_conf,
            "ap_conf": ap_conf,
            "nms_iou": nms_iou,
            "match_iou": match_iou,
        },
        "overall": overall,
        "by_source": by_source,
        "artifacts": {
            "json": str(json_path),
            "confusion_matrix_png": str(png_path),
        },
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    render_confusion_matrix_png(
        np.asarray(overall["confusion_matrix"]["counts"], dtype=int),
        overall["confusion_matrix"]["labels"],
        png_path,
        title=(
            f"FabriX-QA {split} Confusion Matrix "
            f"(conf>={operating_conf}, IoU>={match_iou}, sha={str(model_sha)[:12]})"
        ),
    )
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    """CLI entry point writing JSON and PNG evaluation reports into artifacts/."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "ai/datasets/processed")
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "artifacts/evaluation/baseline_v2",
    )
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--ap-conf", type=float, default=0.001)
    parser.add_argument("--iou", type=float, default=0.7)
    parser.add_argument("--match-iou", type=float, default=0.5)
    parser.add_argument(
        "--include-test",
        action="store_true",
        help="Explicitly evaluate the held-out test split in addition to val (never tune on test).",
    )
    args = parser.parse_args()

    detector = FabricDetector(
        weights=args.weights,
        device=args.device,
        confidence=args.ap_conf,
        iou=args.iou,
    )
    splits = ("val", "test") if args.include_test else ("val",)
    for split in splits:
        report = evaluate_split(
            args.dataset,
            args.output,
            split=split,
            detector=detector,
            operating_conf=args.conf,
            ap_conf=args.ap_conf,
            nms_iou=args.iou,
            match_iou=args.match_iou,
        )
        macro = report["overall"]["macro"]
        print(
            json.dumps(
                {
                    "split": split,
                    "images": report["overall"]["images"],
                    "macro": macro,
                    "sources": {
                        src: {
                            "images": data["images"],
                            "map50": data["macro"]["map50"],
                            "f1": data["macro"]["f1"],
                        }
                        for src, data in report["by_source"].items()
                    },
                    "json": report["artifacts"]["json"],
                    "png": report["artifacts"]["confusion_matrix_png"],
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()

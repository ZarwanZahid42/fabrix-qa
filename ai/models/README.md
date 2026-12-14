# FabriX-QA detector — baseline v3 prototype

**Adopted:** 2026-12-06. `ai/models/best.pt` is now the fine-tuned YOLOv8n **Baseline v3**
detector and the default checkpoint for local image, file-video, and upload-demo inference.
The previous Baseline v2 checkpoint is retained locally at `ai/models/best_v2.pt` (6,252,970 bytes).
Prototype detector training is complete for v3; this is not production acceptance or completion
of the CNN classifier, autoencoder anomaly track, heatmap, or fusion pipeline. Weights remain Git-ignored.

The local FastAPI upload → provisional grading → Next.js results workspace (`YOLOv8n · Baseline v3`)
loads `ai/models/best.pt` through the persistent warm AI worker. See `docs/Demo.md` for commands,
API limits, and honest scoring caveats. Annotated video is returned as browser-playable VP8/WebM;
this integration adds no production quality or unseen-roll claim.

## Artifact identity and provenance

- File: `ai/models/best.pt`, 6,254,122 bytes (local copy also retained as `ai/models/best_v3.pt`; prior v2 retained as `ai/models/best_v2.pt`).
- SHA-256: `113b67e74d79c849669061a791aedadfee6842b84f6659820680aa8460322453`.
- Colab training run: `baseline_v3_20261206T070917Z_dba3282a`, trained in Google Colab on `ai/datasets/processed_v3` (`train: detector_train.txt`).
- Base architecture & schedule: fine-tuned from `yolov8n.pt`, image size 640, batch 8, AdamW, seed 42, AMP enabled, patience 15, **early stopping at epoch 35 of 80**.
- Dataset training policy (`processed_v3`): MVTec `carpet`/`grid` physical-subtype remap (`thread -> weave_error`, `hole -> hole`, `metal_contamination`/`glue -> foreign_object`, `color -> stain`, with `cut`/`bent`/`broken` excluded from detector outputs), `rmshashi` `weak_full_image` boxes excluded from `detector_train.txt`, and class-balance caps (`--max-class-multiple 2.0`). Offline training augmentation in `ai/preprocessing/build_dataset.py` uses seeded OpenCV/NumPy transforms (`albumentations` was removed from `build_dataset.py` and `ai/requirements.txt` after Windows Application Control blocked its `stringzilla` native binary).

## Baseline v3 validation metrics (`processed_v3` `val` split, 206 images)

Overall `val` metrics (`206` images):

- **Ultralytics validation:** `mAP50 = 0.389`, `mAP50-95 = 0.251`.
- **Offline evaluator (`ai/evaluation/confusion_matrix.py` at `conf = 0.25`, `IoU = 0.5`):** macro `mAP50 = 0.411`, `mAP50-95 = 0.273`.

> **Note on tracked JSON:** Tracked `ai/models/validation_metrics.json` remains the historical 2026-09-13 v2 validation report (`mAP50 = 0.7397`, `mAP50-95 = 0.4641` on the pre-v3 `processed/` split that included weak whole-image `rmshashi` training/validation boxes and coarse MVTec `pattern_break` labels). Full v3 evaluator outputs are written to ignored `artifacts/` by `ai/evaluation/confusion_matrix.py`.

### v3 per-class AP50 (`val`, 206 images)

| ID / class | v3 AP50 | Notes |
|---|---:|---|
| 0 `hole` | 0.225 | Real localized boxes only (`rmshashi` weak whole-image boxes excluded from v3 training) |
| 1 `weave_error` | 0.232 | Real localized boxes across AITEX, TILDA, and remapped MVTec `thread` |
| 2 `stain` | 0.845 | Strongest class across TILDA and remapped MVTec `color` |
| 3 `foreign_object` | 0.339 | TILDA, AITEX, remapped MVTec `metal_contamination`/`glue`, plus train-only synthetic |
| 4 `crease` | 0.665 | Very small validation support (**3 boxes**) |
| 5 `edge_damage` | 0.03 | Scarce validation support (`2–3` boxes from correlated AITEX tiles) |
| 6 `pattern_break` | N/A | **0 real samples in v3 — unsupported** (autoencoder track planned) |
| 7 `aitex_unmapped` | N/A | Reserved untrained bucket (0 samples) |
| 8 `tilda_unmapped` | N/A | Reserved untrained bucket (0 samples) |

### Per-source mAP50 comparison (`v2 -> v3` on `processed_v3` `val`)

| Source | v2 mAP50 | v3 mAP50 | Interpretation |
|---|---:|---:|---|
| MVTec (`carpet`/`grid`) | 0.00 | 0.51 | Remapping physical subtypes (`hole`, `weave_error`, `stain`, `foreign_object`) unlocked real localized MVTec detection (`0.00` in v2 because v2 mapped all MVTec defects to `pattern_break`) |
| TILDA | 0.74 | 0.77 | Improved localized accuracy on real woven-fabric defects |
| AITEX (`31` val images) | 0.46 | 0.49 | Slight gain on tiled narrow-strip defects; validation sample size remains small (`31` images) |
| `rmshashi` | 0.92 | 0.00 | **Caveat:** `rmshashi` uses weak whole-image boxes and was excluded from v3 training, so `0.00` at `IoU >= 0.5` against full-frame boxes is partly a metric artifact; v2's `0.92` reflected memorizing whole-image boxes |

## Caveats and known limitations

- **`rmshashi` metric artifact:** `rmshashi` annotations are weak whole-image bounding boxes (`[0, 0, W, H]`) and were intentionally excluded from `detector_train.txt` in v3 so the detector stops predicting full-frame boxes. Tighter localized predictions do not reach `IoU >= 0.5` against whole-image ground-truth boxes, making `rmshashi`'s `0.00` mAP50 partly an evaluation-box artifact, whereas v2's `0.92` reflected training directly on those weak full-frame boxes (which also inflated v2's headline `0.74` mAP50).
- **`pattern_break` unsupported in v3:** After remapping MVTec `carpet`/`grid` defects to their physical subtypes, `pattern_break` has **zero real samples** in `processed_v3` and is unsupported by the v3 detector. The **convolutional autoencoder anomaly track** is the planned approach for open-set / pattern anomalies until genuine printed-pattern defect data is added.
- **Small validation sets and split limits:** Held-out counts are small (`206` total `val` images, `AITEX` `31` images, rare classes such as `crease` and `edge_damage` having only `2–3` boxes from correlated source strips). Splits are **image-level** (exact duplicates and AITEX parent strips grouped), **not roll-held-out**, so **no unseen-roll generalization is claimed**.
- **Training schedule:** Training stopped early at **epoch 35 of 80** under validation patience (`15`). Reserved IDs `7` and `8` remain untrained placeholders and must never be presented as learned defect categories.

## Run locally (repository root, separate AI environment)

```powershell
.\ai\venv\Scripts\python.exe ai/inference/run_detection.py path/to/fabric.png artifacts/detection.png
.\ai\venv\Scripts\python.exe edge/stream_handler.py path/to/input.mp4 artifacts/annotated.mp4
.\ai\venv\Scripts\python.exe -m ai.evaluation.confusion_matrix --weights ai/models/best.pt --dataset ai/datasets/processed_v3 --output artifacts/eval_v3_on_v3
.\ai\venv\Scripts\python.exe -m unittest ai.inference.test_detection -v
```

Both inference entry points default to `ai/models/best.pt` regardless of working directory.
Options: `--weights` (trusted local checkpoint only, e.g. `ai/models/best_v2.pt` for historical comparison), `--device` (default CPU),
`--conf` (default 0.25). Shared inference uses 640-square letterboxing, IoU 0.7,
class-agnostic NMS (`agnostic_nms=True`, so one physical defect gets one class label
instead of overlapping `weave_error`/`hole` boxes that inflated provisional demo points),
`1e-3` px float overshoot clamping,
and returns boxes in original-frame pixel coordinates. Missing weights or wrong class maps
fail explicitly; no pretrained download/fallback occurs. Only trusted PyTorch files should be loaded.

Video processing loads one model, processes every frame without accumulating a
frame queue, draws class/confidence labels, and preserves dimensions/FPS. MP4
uses mp4v; AVI uses MJPG; demo upload output uses VP8/WebM. Existing outputs are never overwritten. Odd dimensions,
invalid FPS, detectable truncation or codec failure are explicit errors. Outputs
are decoded fully before publication. Per-frame detections/timestamps and the
model hash live in `video_stage_*/frames.jsonl` and `summary.json` beside the
output. Audio is not preserved; camera reconnect, live ROI/tiling, tracking, validated four-point grading, CNN classification, autoencoder anomaly scoring, and heatmaps remain future work.

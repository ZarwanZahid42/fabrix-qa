# FabriX-QA Architecture

**Version:** 1.10
**State:** Target architecture plus implemented local Baseline v3 detector/grading/upload-results prototype (warm NDJSON AI worker) and v3 dataset/evaluation tooling
**Last updated:** 2026-12-06

## 1. Architectural principles

- One Python backend: FastAPI owns REST, native WebSockets, authentication, grading orchestration, alerts, and persistence. There is no Node.js API server.
- Edge processing is bounded and failure-aware; slow consumers must not grow memory without limit.
- The AI pipeline produces evidence and provenance, not only a label.
- PostgreSQL is the system of record for structured business state. MongoDB owns defect-media documents/metadata.
- Scoring rules, model versions, thresholds, and human corrections are versioned and auditable.
- The browser never connects directly to databases, cameras, Twilio, SMTP, or model files.
- Features are implemented phase by phase; this document describes intent, not completed behavior.

## 2. System context

```text
Camera / recorded video
        |
        v
Edge capture (OpenCV: source, timestamp, ROI, bounded frame buffer)
        |
        v
AI/CV pipeline
  YOLOv8 detector -> CNN classifier -> heatmap
          \------ autoencoder anomaly signal ------/
        |
        v
FastAPI application (single backend)
  REST + native WebSocket + JWT RBAC
  grading + yield + alerts + reporting orchestration
        |                    |                    |
        v                    v                    v
 PostgreSQL             MongoDB            Twilio / SMTP
 structured truth       media metadata      external alerts
        \____________________|____________________/
                             |
                             v
              Next.js website dashboard
               Tailwind CSS + Recharts
```

### Implemented local-demo path (updated 2026-12-01)

Next.js `/` → multipart `POST /api/analyze` → FastAPI sync threadpool handler →
one lazy persistent warm NDJSON CLI subprocess using `ai/venv` (`--worker` over
`stdin`/`stdout`) → shared `FabricDetector` / file-video processor → typed
observations → provisional grading → JSON + restricted annotated-media GET →
browser results. There is still only one HTTP backend, and `backend/venv` and
`ai/venv` remain strictly separate with no added dependencies or network queue.

The warm worker loads native libraries (`numpy`, `cv2`, `torch`, `torchvision`,
`ultralytics`) and `ai/models/best.pt` once on startup with 3 bounded startup
retries, automatic restart on unexpected worker exit, a 120-second per-job
timeout (which kills and resets a hung worker), and clean FastAPI lifespan
shutdown. Note that Windows `WinError 4551` (Application Control / Smart App
Control blocking native `.pyd`/`.dll` loads) is an **OS-level policy block**:
keeping a warm worker with startup retries reduces cold-import exposure from
once per upload to once per worker start, **but does not remove the OS-level
block itself** (persistent startup blocks surface `HTTP 503` with `request_id`).

One process-local lock with a bounded 15-second wait (`409` when busy),
`InputValidationError` separation (`422` for user-input media errors vs `500`
with server-logged `request_id` for internal errors), `1e-3` px float boundary
clamping, and bounded uploads/videos limit the demo. Run one backend worker on
loopback only. Artifacts are stored in ignored `artifacts/demo/{uuid}/` with
startup cleanup of `{uuid}` folders older than 24 hours; only completed
PNG/VP8-WebM outputs are published. No database, auth, tracking, or live
WebSockets are implemented. `Demo.md` is the API/limits/runbook reference.
Production edge placement, concurrency and persistence remain open, not decided
by this demo.

## 3. Repository boundaries

| Path | Responsibility | Foundation state |
|---|---|---|
| `frontend/` | Next.js website; future role dashboards/charts/WebSockets | Single-page upload/results demo; other routes remain placeholders |
| `backend/app/api/` | REST routers | Analyze upload and restricted annotated-media routes implemented |
| `backend/app/core/` | Settings, persistence lifecycle, JWT/RBAC primitives | Purpose-only placeholders |
| `backend/app/models/` | PostgreSQL ORM models | Purpose-only placeholders |
| `backend/app/schemas/` | Pydantic boundary contracts | Typed detector/grading/analysis demo contracts; product contracts pending |
| `backend/app/services/` | Grading, yield, notifications, reports | Provisional demo grading and subprocess orchestration; other services placeholders |
| `backend/app/websockets/` | Authenticated live-event connections | Purpose-only placeholders |
| `ai/datasets/` | Dataset instructions/manifests; raw and processed data are ignored | Five local sources audited; separate semantic and anomaly outputs |
| `ai/evaluation/` | Offline checkpoint evaluation, confusion matrices, and per-source breakdown | `confusion_matrix.py` implemented (`val` default, opt-in `--include-test`, outputs under ignored `artifacts/`) |
| `ai/training/` | Reproducible model training entry points | Colab notebook and offline tests; local runners remain placeholders |
| `ai/inference/` | Detector entry point; future fused inference and heatmaps | Shared prototype detector, image CLI and real/mock verification; fusion/heatmaps still placeholders |
| `ai/models/` | Model documentation; weights are ignored | Baseline v3 `best.pt` (`v2` retained locally as `best_v2.pt`), legacy v2 validation JSON, and v3 model card |
| `ai/preprocessing/` | Offline annotation conversion, letterboxing, augmentation, source audit, and verification | Config-driven dataset builder (`SOURCE_REGISTRY`), seeded OpenCV/NumPy transforms (`albumentations` removed), MVTec physical remap, `audit_sources.py`, weak-free balanced `detector_train.txt`, and 27 regression tests; live ROI integration remains a placeholder |
| `edge/` | Frame processing and future camera/ROI integration | Every-frame file-video annotation implemented; live camera/ROI still placeholders |
| `docker/` | Local Compose topology and database init hooks | Infrastructure scaffold |
| `docs/` | Living product, architecture, rules, phases, design, memory | Initial baseline |

## 4. Runtime responsibilities

### 4.1 Edge capture

`stream_handler.py` implements local file-video decoding, sequential frame inference, annotation, frame-index/nominal-time logs and verified encoding. It shares one `FabricDetector` from `ai/inference/run_detection.py`, defaults to `ai/models/best.pt`, and retains original dimensions/FPS without accumulating frames. Output publication follows a complete decode check; no overwrite is allowed. MP4/mp4v, AVI/MJPG and browser-playable WebM/VP8 are supported, without audio. The authorized upload demo passes short, bounded files through FastAPI; this is not a live camera transport design. Live capture/reconnect, sampling/backpressure across services and camera timestamps remain future work. `roi_selector.py` is still a placeholder.

Prototype image/frame inference enforces the checkpoint's exact nine-name map,
uses BGR arrays and 640-square letterboxing, and exposes original-image pixel boxes,
confidence and model SHA-256. It is not yet the versioned production/fusion event
contract. CPU is the portable default; confidence 0.25, IoU 0.7, and class-agnostic NMS
(`agnostic_nms=True`, preventing overlapping per-class `weave_error`/`hole` boxes on one defect) are uncalibrated
prototype settings. Missing weights fail without a pretrained fallback. No live
AITEX tiling/merge strategy is implemented, so wide-strip inference still needs
ROI/tiling validation. See `ai/models/README.md` for commands and measured limits.

### 4.2 AI/CV pipeline

A frame contract should contain frame ID, capture time, line/camera/roll IDs, ROI transform, and image array. The inference result should contain:

- detector boxes, class-agnostic objectness/confidence, and inference time;
- CNN class probabilities for hole, stain, weave error, and pattern break;
- autoencoder anomaly score and calibration version;
- accepted/rejected fusion decision and reason;
- heatmap/media references;
- model names, weight hashes/versions, preprocessing version, and device.

The CNN architecture, heatmap technique, and fusion rule remain open until dataset experiments. Training and inference transforms must share a versioned contract.

### 4.2.1 Implemented offline dataset preparation and evaluation

The user authorized dataset preparation before the rest of Requirements & Design
is complete. `ai/preprocessing/build_dataset.py` uses a declarative `SOURCE_REGISTRY`
(`--extra-sources`) with adapters for folder-classified, YOLO-box, AITEX-mask,
ZJU-XML, and MVTec-subtype sources, validates and hashes source pixels/annotations,
groups exact duplicates before an 80/10/10 source-image split, prepares 640x640
inputs, and applies seeded training-only OpenCV/NumPy transforms (`albumentations`
was removed after Windows Application Control blocked its `stringzilla` binary). AITEX alone
uses native 256x256 tiles with stride 192, positive-mask coverage and capped
sampled backgrounds. Tile coordinates and copies inherit the strip's split;
other sources retain their existing full-image transforms. The planned CC0 Kaggle
Fabric Stain Dataset (`priemshpathirana`) has not been downloaded yet, so extra
source adapters have only been verified against stand-in unit-test fixtures. This
is offline tooling, not live inference.

For v3 dataset builds (into a fresh output directory; legacy `processed/` was left
untouched), `data.yaml` sets `train: detector_train.txt`, which excludes `rmshashi`
`weak_full_image` labels and `classification_only` strips while retaining `rmshashi`
in `classification_{train,val,test}.jsonl`. `detector_train.txt` also caps per-class
counts to `ceil(min_populated_priority * max_class_multiple)` (default `2.0`),
preferring real unaugmented originals first and interleaving round-robin across
sources (`detector-train-balance.json`). MVTec `carpet`/`grid` subtypes map to
their physical classes (`thread -> weave_error`, `hole -> hole`,
`metal_contamination`/`glue -> foreign_object`, `color -> stain`), while `cut`,
`bent`, and `broken` default to detector exclusion (`--mvtec-map`, retained in
`source-manifest.jsonl`), leaving **`pattern_break` with zero real samples** until
a printed-pattern source is added. `ai/preprocessing/audit_sources.py` checks
cross-source exact `pixel_sha256` duplicates and enforces minimum independent
source diversity (`--min-sources`). `ai/evaluation/confusion_matrix.py` computes
offline `val` (and opt-in `--include-test`, never `train`) per-class and per-source
confusion matrices, P/R/F1, and 101-point AP50/AP50-95 into ignored `artifacts/`.

`processed/anomaly/data.yaml` serves ZJU binary localization;
Native ZJU data is excluded from semantic detector/classifier training. Explicitly
tagged procedural derivatives may use original ZJU normal training backgrounds;
their semantic label comes from the inserted defect, not ZJU's binary annotation.
Normal-only manifests
select ZJU autoencoder training samples. Semantic classification manifests retain
AITEX's two positive samples with unavailable localization. Strong-only lists
exclude weak rmshashi boxes and synthetic derivatives for real-only detector evaluation.

`synthetic_defects.py` is an optional post-build extension for crease, edge_damage
and foreign_object. Seeded recipes write train-only lossless images, insertion
masks and YOLO boxes, tagged with generator/background provenance. Real payload
metadata and held-out file-content snapshots guard against unintended changes.
Synthetic-only and real-only lists support controlled ablation. The default
detector train directory includes both; native anomaly examples remain unchanged.
An existing synthetic layer locks the real base against in-place rebuilds so
derivatives cannot become silently detached from their recorded backgrounds.

Edge recipe revision 2 replaces the original border-only sawtooth proxy with
coherent notches and inward near-edge cuts, using destination-aware contrast.
`refresh_synthetic_edge.py` stages/verifies the replacement and retains prior
payloads and metadata for recovery; it does not change other class recipes or
real/held-out data. `audit_yolo_labels.py` independently audits every semantic
label, including finite/range/corner checks and separately reported subpixel
warnings. Valid labels do not prove numerical stability during GPU training.

Stable taxonomy, original source labels, researched mappings, annotation repair
decisions and output verification are documented in `ai/datasets/README.md`.
The dataset taxonomy includes foreign_object, crease and edge_damage alongside
the four product categories; no automatic production grading policy for these
extra categories is implemented. In the pre-v3 build, MVTec subtypes acted as a
coarse `pattern_break` proxy; in v3 builds, MVTec maps to physical defect classes
and `pattern_break` has zero real samples until printed-pattern data is added.
Raw SHA-256, decoded-pixel SHA-256, annotation hashes, native split metadata,
parent IDs, split membership, transforms and augmentation seeds remain in the
ignored manifests. No raw data or models are committed.

Exact duplicate isolation does not prove unseen-roll generalization. Custom
splits are not official ZJU/MVTec benchmark splits. Full-image rmshashi labels
are weak localization and are excluded from v3 `detector_train.txt` while retained
for classification manifests. AITEX tiling now avoids full-strip detail loss, but
overlapping tiles are correlated, rare classes remain sparse, and curated
negative sampling changes evaluation prevalence. These limitations must inform
subsequent training experiments and reported metrics; tiling is not a measured
accuracy improvement yet.

### 4.2.2 Manual Colab training workflow (Baseline v3 adopted)

`ai/training/colab_train_yolo.ipynb` remains the baseline training entry point.
It installs standard Ultralytics 8.4.133 and PyYAML 6.0.3 in Colab while retaining
the runtime's CUDA PyTorch/torchvision stack; local headless/CPU requirements are
not installed into Colab. No local dependency graph changes are required.
The notebook extracts a user-supplied Drive ZIP to local runtime storage,
validates semantic labels and manifest/split provenance, supports v3
`train: detector_train.txt` (rejecting any `weak_full_image` leakage and writing
a resolved `detector_train_colab.txt` runtime list) alongside legacy
`train: images/train`, and writes a separate runtime YAML without changing data.
It preserves all nine stable IDs and prints absent classes as such.

COCO-pretrained YOLOv8n fine-tunes on the configured semantic training list,
selecting checkpoints on validation only. Test data is inventoried, not evaluated
or tuned against. Run-specific checkpoints, `run_metadata.json`, `results.csv`,
`args.yaml`, `pip-freeze.txt`, and `validation_metrics.json` persist on Drive and
have their exact Drive paths verified and printed in the final export cell, which
also copies the best checkpoint to top-level `FabriX-QA/best.pt` while preserving
any prior copy. Local `train_yolo.py` intentionally remains comment-only until a
local/automated runner is requested. Notebook preflight checks are not GPU
execution, measured accuracy or a trained artifact. The notebook standardizes the
Drive ZIP variable as `DATASET_ZIP_PATH`, labels new runs `baseline_v3_...`
(`notebook_dataset_as_of: "2026-12-01"`), and leaves AMP (`amp=True`) and `AdamW`
optimizer settings unchanged rather than asserting a guessed stability fix.

On 2026-12-06, YOLOv8n Baseline v3 (`baseline_v3_20261206T070917Z_dba3282a`, trained
in Colab on `ai/datasets/processed_v3` with early stopping at epoch 35/80) was
adopted as `ai/models/best.pt` (`SHA-256 113b67e74d79c849669061a791aedadfee6842b84f6659820680aa8460322453`),
with the earlier 2026-09-13 v2 checkpoint kept locally as `ai/models/best_v2.pt`.
On `processed_v3` `val` (`206` images), Ultralytics reports `mAP50 = 0.389`,
`mAP50-95 = 0.251` (`confusion_matrix.py` at `conf = 0.25`, `IoU = 0.5`: macro
`mAP50 = 0.411`, `mAP50-95 = 0.273`), improving localized per-source `mAP50` across
`MVTec` (`0.00 -> 0.51`), `TILDA` (`0.74 -> 0.77`), and `AITEX` (`0.46 -> 0.49`)
while `rmshashi` drops `0.92 -> 0.00` because its weak whole-image boxes were
excluded from v3 training. `pattern_break` has zero real samples in v3 and is
unsupported by the detector (the autoencoder anomaly track is planned). Image-level
splits, small validation sets (`AITEX` `31` images, rare classes `2–3` boxes), and
untested roll-held-out/live-FPS conditions remain explicit limits in `ai/models/README.md`.

### 4.3 FastAPI backend

Planned logical layers:

```text
API/WebSocket adapters
        |
Pydantic contracts + JWT/RBAC dependencies
        |
Application services (inspection, grading, alerts, reports)
        |
Persistence adapters (SQLAlchemy/asyncpg, PyMongo Async API)
        |
PostgreSQL and MongoDB
```

Route handlers should translate protocols, not contain grading or model logic. WebSocket messages require explicit event names and schema versions. Background alert delivery must not block the frame/inference path; the concrete in-process/background mechanism is deferred and no Redis/Celery dependency is assumed.

### 4.4 Next.js website

The App Router website consumes REST for queries/commands and native WebSocket events for live updates. Backend authorization is authoritative; client-side role checks exist only for navigation and user experience. Recharts receives aggregated/time-series payloads rather than raw database data.

## 5. Data ownership

### PostgreSQL: structured system of record

Planned concepts include users, roles, production lines, cameras, fabric rolls, inspections, defect events, four-point rule sets, score contributions, roll grades, grade corrections, alerts, notification attempts, report jobs, and audit events. Exact tables and migrations are designed in the integration phase.

### MongoDB: defect-media documents

A media document should link to a PostgreSQL defect-event ID and include capture timestamp, media kind, dimensions, encoding/storage reference, heatmap metadata, model provenance, and retention state. Cross-database operations cannot be atomic; the service must use stable IDs, idempotent writes, and reconciliation for partial failure.

Binary storage versus filesystem/object reference is deliberately unresolved. Base64-in-JSON is not the default because of size overhead.

## 6. Event and data flow

### Accepted defect

1. Edge captures, timestamps, crops ROI, and submits a frame.
2. AI returns detection/class/anomaly evidence and heatmap output.
3. Backend validates the event and assigns stable IDs.
4. Structured event/provenance is persisted in PostgreSQL.
5. Media metadata/document is persisted in MongoDB with the same stable reference.
6. Four-point aggregation updates the active roll using a versioned rule set.
7. An authorized WebSocket event is broadcast.
8. If policy triggers, notification attempts are queued and their outcomes recorded.

Idempotency keys based on line/camera/roll/frame/detection identity must prevent duplicate persistence after retries.

### Roll completion

1. Freeze the inspected length/width and rule-set version.
2. Validate coverage and unresolved persistence errors.
3. Sum score contributions and normalize to points per 100 square yards.
4. Map the score to configured A/B/C/D grade and calculate yield loss.
5. Persist the immutable computed result.
6. Broadcast the grade event and make the roll available to reports.
7. Any later correction creates an audit record rather than erasing the original.

## 7. Security architecture

- Short-lived signed JWT access tokens with role and subject claims; refresh/session design is deferred.
- Passwords hashed with Argon2 through `pwdlib`.
- Deny-by-default FastAPI dependencies for role-protected operations.
- WebSocket authentication at connection time plus authorization by line/scope.
- Secrets loaded from environment and excluded from source control.
- CORS restricted to configured website origins.
- Input limits for uploads/messages and safe media content types.
- Audit events for authentication, policy changes, grade corrections, user changes, and exports.
- TLS and reverse proxy are deployment-phase concerns, not implemented in the scaffold.

## 8. Deployment topology

The local scaffold uses Docker Compose for Next.js, FastAPI, PostgreSQL, and MongoDB. Model training is not part of the web Compose path and may require a separate CUDA-enabled environment. Production hardening will add immutable frontend images, non-root containers, health/readiness checks, backups, secret management, TLS termination, resource limits, and documented restore procedures.

## 9. Technology decisions

| Decision | Rationale |
|---|---|
| FastAPI as the only backend | Native async REST/WebSocket support and a coherent two-person-team architecture |
| Next.js website only | Meets dashboard/reporting needs without mobile scope |
| PostgreSQL + MongoDB | Separates relational/audited business data from flexible media metadata |
| PyMongo Async API, not Motor | Motor is deprecated; avoids beginning new work on a retiring driver |
| `ultralytics-opencv-headless` | Retains Ultralytics imports while avoiding duplicate GUI/headless OpenCV wheels in containers |
| Python 3.12 / Node 22 baseline | Current supported runtimes with broad package compatibility |
| No Redis/Celery in foundation | Not required by the stated stack; add only if measured delivery/reliability needs justify it |

## 10. Open architecture decisions

- In-process versus separate edge/AI runtime after performance measurement.
- Internal event queue/backpressure strategy.
- Media bytes versus managed file/object references and cleanup process.
- JWT refresh/revocation model.
- Four-point specification, grade mapping, and yield-loss formula.
- CNN architecture, heatmap method, and fusion calibration.
- WebSocket event envelope/versioning.
- Notification retry, cooldown, and dead-letter behavior.

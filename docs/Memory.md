# FabriX-QA Memory

> **Mandatory:** Every human or AI agent must read this file before starting any task.
> **Mandatory:** After every task, append/update this file and every affected living document.
> This is the single source of truth for what is actually built and decided. Target architecture is not implementation.

## Current state

| Field | Value |
|---|---|
| Date | 2026-12-11 |
| Branch observed | `features/kaynat` |
| Active stage | Merged `dev` (persistent warm AI worker, artifact cleanup, `ai/evaluation/`, `ai/preprocessing/audit_sources.py`) into `features/kaynat` while preserving Module 1 OpenCV `Preprocessed` ROI preview, Module 4 `POST /analyze-roll` multi-image roll batch ASTM D5430-13 aggregation, SQLite-backed users & machine defect reports (`/maintenance`), Argon2id + PyJWT 3-role & shift authentication (`/login`, `/signup`, `/auth/*`), OpenCV Golden Sample baseline, and Warm Linen & Terracotta Next.js workspace |
| Product implementation | Offline preprocessing, image/file-video detector, OpenCV runtime preprocessing preview, single & multi-image roll ASTM D5430-13 backend grading/recalculation engine, SQLAlchemy SQLite persistence (`users` with `employee_id` & `default_shift`, `machine_reports`), Argon2id + HS256 JWT 3-role + shift RBAC (`operator`, `manager`, `maintenance`), OpenCV Golden Sample store, and connected Warm Linen & Terracotta Next.js workspace (`/login`, `/signup`, `/` Inspect, `/maintenance`) |
| Next task | Rehearse single-sample and multi-image roll batch workflows with independent real fabric frames; validate physical camera-rig pixel-to-inch calibration and temporal video tracking before extending to multi-route DB/JWT workflows |
| Team/product constraint | Two-person student team; website only; one FastAPI backend |

The repository now contains a verified loopback-only upload → real YOLO detection → provisional grading → browser results prototype, plus offline preparation/training tooling and the original Docker scaffold. See `docs/Demo.md` for exact run commands, API contract and limits. It does **not** contain authoritative size/area-based four-point scoring, physical-roll tracking/deduplication, authentication, database models/migrations, live camera/ROI, CNN/autoencoder fusion, heatmaps, alerts, reports or the full role-gated dashboard. Demo points/grades are explicitly placeholders, not quality certification.

## What is built now

### Root and infrastructure

- `AGENTS.md` is the concise repository entry point for agents and directs them to Memory, Rules, and Phases as the policy source of truth.
- `.github/workflows/ci.yml` runs the exact `backend` and `frontend` jobs for pull requests targeting `main` or `dev`.
- The CI backend job uses Python 3.12 and runs Ruff, Black, and pytest; the frontend job uses Node.js 22 and runs npm install, lint, and build.
- `.gitignore` covers Python, Node/Next.js, environments, secrets, datasets, model weights, generated media/reports, database volumes, notebooks, editors, and logs.
- `.env.example` contains placeholders for application, JWT, PostgreSQL, MongoDB, Twilio, SMTP, frontend endpoints, all three model paths, inference thresholds, camera/ROI, physical fabric measurements, grade thresholds, and alert policy.
- `docker/docker-compose.yml` defines local frontend, backend, PostgreSQL, and MongoDB services and named volumes.
- PostgreSQL and MongoDB init files contain purpose comments only; no application schema is implemented.
- `README.md` explains scope, status, structure, setup, safety, workflow, and documentation.

### Frontend

- Next.js App Router shell with React, Tailwind CSS, and Recharts dependencies (`build` script uses `next build --webpack` so production builds succeed on both Ubuntu CI and Windows WASM SWC hosts).
- Root `/` is a working single-page Warm Linen & Terracotta light-first inspection workspace (with Light/Dark switch) preserving `01 Choose a sample`, `02 Detection evidence`, and `03 Inspection summary` and wired end-to-end to all ASTM D5430-13 backend APIs:
  - Header `Role: Operator | Manager` segmented switch persisted in `localStorage`, sending `X-User-Role` on every request and locking Manager-only controls (`Set as Golden Baseline`, `Export Strict`, and `Acknowledge` alert) with a `"Manager role required"` tooltip in Operator mode.
  - Floating coral escalation toast triggered on `grade === "C"` or `track_alignment_warning === true` (`POST /alerts/acknowledge`).
  - Golden Sample baseline registration (`POST/GET /baseline/golden`) with `"Golden Baseline Active ✓"` badge, plus `Grading Preset: Standard | Export Strict` selector.
  - Multi-image roll upload (`multiple` PNG/JPEG selection + `+ Add more`), horizontal **Roll Batch Thumbnail Strip** (`Roll Batch: N Frames Selected`) with per-frame mini previews, active terracotta selection border, and live color-coded frame grade badges (`Frame 1 · Grade A`, `Frame 2 · Grade B`, etc.), plus `Analyze Roll (N Images) →` / `Analyze sample →` CTA.
  - `02 Detection evidence` mode bar in exact order `Boxes`, `Heatmap`, `Preprocessed` (OpenCV grayscale + denoise + CLAHE + sage ROI boundary preview), `Original`, plus `Zoom 1.5x`, `Edge Latency: X ms · Frame K of N` overlay badge, and keyboard shortcuts `1 Boxes · 2 Heatmap · 3 Preprocessed · Z Zoom` (plus `4` for `Original`).
  - Confidence-weighted honey-amber `Needs Review` pills (`25%–45%` confidence) and per-frame false-positive dismissal + `Undo` synced with `/recalculate-grade`, updating both the frame's thumbnail grade badge and combined roll metrics live.
  - Real `ASTM 4-POINT GRADE` card (`pts / 100 sq. yds` and `X% Clean Yield (clean/total Frames)`), `PENALTY POINTS` card (`total_roll_penalty_points` with `(Max 4/frame)` per-frame breakdown + Golden Baseline similarity), cross-frame `SPATIAL DEFECT MAP` with vertical X-track alignment guide line + `"⚠ Track Alignment"` pill, dynamic `GRADE BANDS`, and multi-frame `Export Certificate` (`POST /report/certificate`), plus session recall strip.
- Planned multi-route dashboard/auth pages from the earlier scaffold remain non-functional placeholder views.
- `lib/analysis.ts` implements typed runtime-checked single & multi-image roll ASTM D5430-13 API clients (`analyzeFile`, `analyzeRollFiles`, `parseRollAnalysis`), `X-User-Role` headers, and synchronized multi-frame recalculation helpers, verified by 6 unit tests in `tests/analysis.test.mjs`.
- No Node.js backend, Socket.IO, state library, cryptographic JWT auth, Recharts trend views, or multi-page role UI is implemented. Next's automatic agent-rule generation is disabled to preserve root `AGENTS.md`.

### Backend

- FastAPI exposes `/health`, backward-compatible `POST /api/analyze` (now returning `preprocessed_image` and `latency_ms`), multi-image roll batch `POST /analyze-roll` (`/api/analyze-roll`), restricted `GET /api/results/{analysis_id}/{filename}` for completed annotated PNG/WebM media, multi-frame-aware `POST /recalculate-grade` (`/api/recalculate-grade`), `GET/POST/PUT /grading/thresholds` (`/api/grading/thresholds`), `GET/POST /baseline/golden` (`/api/baseline/golden`), `POST /alerts/acknowledge` & `GET /alerts/escalations` (`/api/alerts/...`), and multi-frame `POST /report/certificate` (`/api/report/certificate`), with loopback CORS allowlisting (`Content-Type` and `X-User-Role`).
- `app/services/preprocessing_service.py` generates Module 1 OpenCV `preprocessed_image` base64 PNG data URLs (grayscale conversion, bilateral/Gaussian noise reduction, CLAHE + subtle weave contrast enhancement, and a subtle `#3A7D63` sage-green active ROI boundary rectangle), plus bounded per-frame `original_image` and thermal `heatmap_image` data URLs for roll batch frames without exposing raw uploaded files on `/api/results/...`.
- `app/services/grading_engine.py` (`evaluate_inspection` and `evaluate_roll_inspection`) implements the **ASTM D5430-13 4-Point Digital Grading & Quality Analytics Engine**: configurable `pixels_per_inch` (default `25.4`) and `fabric_width_inches` (default `60.0`), physical size-band points (`<=3 in` 1 pt, `<=6 in` 2 pts, `<=9 in` 3 pts, `>9 in` 4 pts, plus Hole rule `<=1 in` 2 pts / `>1 in` 4 pts), per-frame Max 4 Points cap summed into `total_roll_penalty_points`, roll-length 100 sq. yds normalization, `standard` (`0–20` A, `21–40` B, `>40` C) vs. `export_strict` (`0–12` A, `13–28` B, `>28` C) buyer presets, confidence-weighted review flags (`needs_review: true` below `0.45`), `clean_yield_percent = (clean_frames_count / total_frames) * 100`, per-frame `FrameGradeSummary` breakdowns, and cross-frame `±5%` normalized X-track recurring defect alignment warnings.
- `app/services/baseline_service.py` provides an in-memory + JSON-file-backed Golden Sample store using OpenCV (`opencv-python-headless==5.0.0.93` + `numpy==2.5.2`, matching `ai/requirements.txt` pins) to compute 32-bin grayscale histograms, Laplacian variance, and Canny edge density and evaluate `baseline_similarity_score` (`0–100%`) plus `weave_deviation_flag` during `/api/analyze`.
- `app/core/security.py` enforces lightweight header RBAC (`X-User-Role: operator` default or `manager`), returning `403 Forbidden` when operators attempt manager-restricted actions (setting Golden Sample baseline, acknowledging Grade-C escalations, overriding strictness thresholds, or issuing manager-approved certificates). Signed JWT/Argon2 user authentication and PostgreSQL/MongoDB persistence remain future Phase 3 work.
- `tests/test_health.py`, `tests/test_grading_engine.py`, and `tests/test_analyze.py` verify 35 fast unit/API tests (plus 3 opt-in real-checkpoint integration tests).
- The TestClient dependency is explicitly pinned as `httpx2==2.12.0`; `httpx` is also installed independently through FastAPI-Mail's requirements.
- Backend invokes the separate AI venv as a bounded private subprocess for YOLO inference, not a second network service or queue.
- Backend Dockerfile targets Python 3.12.

### AI and edge

- AI directories exist for datasets, notebooks, training, inference, models, and preprocessing.
- `ai/venv` is a separate local Python 3.12 environment with the complete pinned AI/CV stack installed and `pip check` passing. The 2026-09-05 run reports Python 3.12.14; prior setup verification reported 3.12.13. This task did not install or upgrade dependencies or runtimes. The environment is ignored by Git.
- The default Windows/PyPI install was verified as CPU-only: PyTorch `2.13.0+cpu`, torchvision `0.28.0+cpu`, `torch.version.cuda is None`, and CUDA is unavailable. OpenCV 5.0.0, Ultralytics 8.4.133, and Albumentations 2.0.8 import together.
- Baseline v2 is now supplied at `ai/models/best.pt` with `validation_metrics.json`, and is the adopted prototype detector. Exact report mAP50 is 0.7397368457536011 and mAP50-95 is 0.46414946906810284. Checkpoint loading and real image/video inference are verified locally. The Colab notebook remains the training entry point; local training runners and live ROI patch extraction remain placeholders. Historical v1 infinite loss is not diagnosed by successful v2 inference.
- `ai/inference/run_detection.py` provides shared checkpoint loading, exact nine-class-map checks, BGR frame inference, original-pixel boxes and image annotation. `edge/stream_handler.py` uses it for bounded every-frame file-video annotation, verified encoding, per-frame logs and model provenance; VP8/WebM now supports browser playback. `ai/inference/analyze_upload.py` bridges the FastAPI demo to these existing entry points. ROI, live capture/reconnect and tracking remain placeholders.
- Five local raw datasets contain 96,885 training candidate source images (plus two excluded TILDA reference images). The AITEX-tiled real baseline has 156,371 outputs. A disclosed, verified 390-image synthetic train-only extension brings the active total to 156,761: 5,025 semantic detector images, 151,734 unchanged ZJU anomaly images and two classification-only positives. AITEX still has 530 outputs (528 detector tiles/copies plus two untiled classification-only strips). Raw/generated payloads, weights, inference outputs and recovery archives remain ignored by Git. The supplied v2 checkpoint/report are local; complete Colab run metadata/logs and v1 artifacts are not. Only provisional demo scoring exists; live camera processing does not.
- `ai/preprocessing/synthetic_defects.py` implements seeded crease, edge_damage and foreign_object appearance proxies using original normal training backgrounds, with exact support masks, YOLO boxes and explicit synthetic/background provenance. It can preview, generate, verify and grow configurable quotas without changing existing real data. Native ZJU remains anomaly-only; only explicitly tagged derivatives receive semantic labels from the procedural insertion.

### Documentation

- `PRD.md`: users, scope, requirements, non-functional goals, four-point distinction, acceptance, open decisions.
- `Architecture.md`: target boundaries, flows, data ownership, security, deployment, decisions, open architecture.
- `Rules.md`: mandatory Memory protocol, protected Git flow, standards, safety, data/AI/security rules.
- `Phases.md`: completed foundation plus the required five-phase checklist.
- `Design.md`: website-only role architecture, dashboard hierarchy, evidence presentation, design tokens, states, charts, accessibility.
- `Memory.md`: this real-state handoff.

## Decisions in force

| Date | Decision | Why |
|---|---|---|
| 2026-08-29 | FastAPI is the only backend; Next.js is the website layer | Matches the requested stack and keeps a two-person FYP maintainable |
| 2026-08-29 | PostgreSQL owns structured/audited state; MongoDB owns defect-media documents/metadata | Provides relational integrity while allowing flexible media metadata |
| 2026-08-29 | Use PyMongo's native async API, not Motor | Motor is deprecated; new code should use the supported async driver |
| 2026-08-29 | Use `ultralytics-opencv-headless` with one headless OpenCV wheel | Preserves Ultralytics/YOLO imports and avoids conflicting OpenCV packages in containers |
| 2026-08-29 | Python 3.12 and Node.js 22 are foundation baselines | Current compatible runtime baselines for pinned packages |
| 2026-08-29 | Use Argon2 through `pwdlib` when password auth is implemented | Modern adaptive password hashing without carrying legacy Passlib/bcrypt scaffold code |
| 2026-08-29 | Do not assume Redis, Celery, MLflow, Zustand, Axios, Socket.IO, ResNet-50, or Grad-CAM | These were not required; add/select only when a measured requirement or experiment justifies them |
| 2026-08-29 | Keep four-point score, A/B/C/D mapping, and yield-loss estimation separate | The four-point method does not define universal project grades or business loss |
| 2026-08-29 | Thresholds and standard-specific defect rules remain placeholders | They require a named standard/buyer specification and textile-domain validation |
| 2026-08-29 | Feature placeholders contain no logic; only minimal framework bootstraps run | The task is scaffold-only while CI/build smoke checks still need valid entry points |
| 2026-08-30 | Keep separate `backend/venv` and `ai/venv` environments | Backend web/test dependencies and the large AI/CV stack have different lifecycles and must not be mixed |
| 2026-09-03 | Restore `httpx2==2.12.0` for Starlette 1.6.0 TestClient | The original pin was correct; upstream documentation, installed source, and runtime verification confirm HTTPX2 is the intended adapter. The 2026-09-02 replacement was mistaken; FastAPI-Mail separately requires HTTPX |
| 2026-09-13 | Authorize local-only demo-v1 grading and one upload/results page, with no auth, roles, navigation or alerts | Explicit user scope proves detection → grade → display without pretending production four-point validation is complete |
| 2026-09-13 | Preserve separate environments using one bounded AI child process per synchronous request | Avoids mixing heavy dependencies or adding an HTTP service/queue; model reload cost accepted for the short-file demo |
| 2026-12-02 | Replace class-only dummy points in `backend/` with ASTM D5430-13 4-point sizing/normalization, `standard`/`export_strict` presets, OpenCV Golden Sample weave stats, `X-User-Role` demo RBAC, and `/report/certificate` while keeping `frontend/` untouched and backward-compatible | Delivers industry-cited four-point math, false-positive recalculation, weave baseline checks, and certificate generation without breaking the existing frontend contract |

## Dependency baselines

Pins were checked against official PyPI/npm metadata on 2026-08-29. On 2026-09-03, Starlette 1.6.0's version-specific PyPI documentation and installed source were checked to confirm the original `httpx2==2.12.0` TestClient pin. HTTPX version checks alone had not established which adapter Starlette intended. Key compatibility pairs are PyTorch 2.13.0 with torchvision 0.28.0, FastAPI 0.141.1 with Pydantic 2.13.5, and Next.js 16.3.3 with React 19.2.8. TypeScript is pinned to 6.0.3 because the current Next.js ESLint parser requires TypeScript below 6.1; the individually newer TypeScript 7.0.2 does not satisfy that peer constraint. ESLint is pinned to 9.39.5 because an eslint-config-next 16.3.3 transitive resolver still restricts ESLint to v9 even though the top-level config advertises ESLint 10 support. Full exact pins live in `backend/requirements.txt`, `ai/requirements.txt`, and `frontend/package.json`.

The AI environment uses the standard PyPI PyTorch distribution, which installed a CPU-only build on this Windows/Python 3.12 machine. CPU-only development needs no non-default command. GPU/CUDA installation must follow the official PyTorch selector for the evaluation machine and be recorded; do not assume the default installation provides GPU support.

## Open decisions / next work

Zarwan explicitly authorized offline dataset preparation ahead of completing the
remaining **Requirements & Design** decisions. That scoped task is now verified.
AITEX tiling is implemented with fixed source-image split groups. Zarwan has now
requested a manual Colab baseline-v1 workflow using all semantic train images,
including synthetic examples and weak full-image labels. The notebook exists;
v2 training is now complete for the prototype and its supplied checkpoint is the
default for image/file-video processing. Exact training-data lineage and historical
nonfinite loss still need run-artifact inspection, not speculative fixes. A real-only strong-label
baseline and controlled synthetic ablation remain separate future experiments.
Do not tune on the final test split or
treat overlapping tiles as independent evidence or weak full-frame labels as
precise localization ground truth. The following product decisions remain open:

1. Select/cite the actual four-point standard or buyer specification and validate size/point rules.
2. Define A/B/C/D and yield-loss policies with domain input.
3. Produce the complete role-permission matrix and user workflows.
4. Review the documented dataset limitations, missing source license/version records, and unseen-roll evaluation policy before model claims.
5. Choose evaluation hardware and measurable targets.
6. Finalize data contracts, schemas, state lifecycles, WebSocket envelope, and security/session model.
7. Review the implemented local upload/results screen; design and usability-test the future role dashboard separately.

## 2026-12-07 — Multi-Image Roll Batch ASTM D5430-13 Aggregation & OpenCV `Preprocessed` Evidence View

- Added `backend/app/services/preprocessing_service.py` (Module 1 OpenCV grayscale conversion, bilateral/Gaussian denoise, CLAHE + unsharp weave contrast enhancement, and subtle `#3A7D63` sage-green active ROI boundary rectangle) and included `preprocessed_image` (`data:image/png;base64,...`) plus `latency_ms` in `POST /api/analyze` and `POST /analyze-roll` (`/api/analyze-roll`).
- Extended `backend/app/schemas/analysis.py`, `backend/app/schemas/grading.py`, `backend/app/services/grading_engine.py` (`evaluate_roll_inspection`), `backend/app/services/analysis_service.py` (`analyze_roll_uploads`), `backend/app/services/report_service.py`, and `backend/app/api/{analyze,grading}.py` + `app/main.py` to support **Multi-Image Roll Batch Analysis** (`1..24` PNG/JPEG frames per roll):
  - Enforces ASTM D5430-13 Max 4 Points Per Frame individually on every frame (`frame_points = min(raw_frame_points, 4)`), sums across all frames into `total_roll_penalty_points`, normalizes `points_per_100_sq_yds` over total roll length, computes `clean_yield_percent = (clean_frames_count / total_frames) * 100`, detects cross-frame `±5%` X-track defect alignment, and returns per-frame `RollFrameResult` + `FrameGradeSummary` items.
  - Updated `/recalculate-grade` and `/report/certificate` to accept multi-frame `frame_dimensions` and return `total_roll_penalty_points`, `clean_frames_count`, `total_frames`, and `frame_summaries`.
- Updated `frontend/lib/analysis.ts`, `frontend/app/page.tsx`, `frontend/app/globals.css`, and `frontend/tests/analysis.test.mjs`:
  - Added `multiple` image upload + `+ Add more` and the horizontal **Roll Batch Thumbnail Strip** (`Roll Batch: N Frames Selected` with per-frame previews, terracotta active border, and live color-coded `Frame K · Grade X` badges) plus `Analyze Roll (N Images) →` CTA in `01 Choose a sample`.
  - Added the `Preprocessed` pill toggle in `02 Detection evidence` (`Boxes`, `Heatmap`, `Preprocessed`, `Original`, `Zoom 1.5x`), shortcut `3` (`1 Boxes · 2 Heatmap · 3 Preprocessed · Z Zoom`), `Edge Latency: X ms · Frame K of N` badge, and per-frame false-positive dismissal updating both frame badges and combined Section 03 roll metrics (`X% Clean Yield (clean/total Frames)`, per-frame penalty breakdown, and cross-frame spatial map).
- Verification: `ruff format --check backend`, `ruff check` (`All checks passed!`), `pip check`, `pytest` (`35 passed, 3 skipped`), `node --experimental-strip-types --test frontend/tests/analysis.test.mjs` (`6 passed`), `npm --prefix frontend run lint`, and `npm --prefix frontend run build` all passed cleanly.

## 2026-12-02 — Frontend connected to ASTM D5430-13, Golden Sample, RBAC, and Roll Quality Certificate APIs

- Updated `frontend/lib/analysis.ts`, `frontend/tests/analysis.test.mjs`, `frontend/app/layout.tsx`, `frontend/app/globals.css`, `frontend/app/page.tsx`, and `frontend/package.json` (`next build --webpack` for WASM SWC compatibility) to connect all 7 backend capabilities into the Warm Linen & Terracotta single-page 3-section workspace without adding extra routes or npm packages:
  1. Header `Role: Operator | Manager` switch persisted in `localStorage` via hydration-safe `useSyncExternalStore`, sending `X-User-Role` on every API request and locking Manager-only buttons with `"Manager role required"` tooltips in Operator mode.
  2. Top-right dusty-rose coral toast (`#FCEAE6` / `#C04A3A`) for `Grade C` and/or `Repeated Track Alignment Warning`, wired to `POST /alerts/acknowledge` for Managers.
  3. `Set as Golden Baseline` (`POST /baseline/golden`) + sage `"Golden Baseline Active ✓"` indicator and `Grading Preset: Standard | Export Strict` selector inside `01 Choose a sample`.
  4. Warm honey-amber `Needs Review` detection pills (`needs_review: true` for 25%–45% confidence) and live false-positive `×` dismissal / `Undo` synchronized with `POST /recalculate-grade`.
  5. Updated `03 Inspection summary` cards: `ASTM 4-POINT GRADE` (`pts / 100 sq. yds · % Yield`), `PENALTY POINTS` (`(Max 4/frame)` + Golden Baseline similarity match/deviation badge), `SPATIAL DEFECT MAP` (vertical alignment guide line + `"⚠ Track Alignment"` amber pill), and dynamic `GRADE BANDS` (`A (0-20) B (21-40) C (40+)` vs. `A (0-12) B (13-28) C (28+)`).
  6. `Export Certificate` button calling `POST /report/certificate` to download the official `RollQualityCertificate` JSON payload.
- Verification: `node --experimental-strip-types --test frontend/tests/analysis.test.mjs` (`5 passed`), `npm --prefix frontend run lint` (0 warnings/errors), `tsc --noEmit` (0 errors), and `npm --prefix frontend run build` passed.

## 2026-12-02 — ASTM D5430-13 backend grading, Golden Sample, RBAC and certificate engine

- Scoped strictly to `backend/` (plus living documentation under `docs/`); zero files in `frontend/`, `ai/`, or `edge/` were modified.
- Added exact project-verified pins `numpy==2.5.2` and `opencv-python-headless==5.0.0.93` (matching `ai/requirements.txt`) to `backend/requirements.txt` for in-process Golden Sample texture analysis and image dimension inspection; verified metadata via `pip show` and dependency graph consistency via `pip check`.
- Replaced class-only dummy scoring in `backend/app/services/grading_engine.py` with the **ASTM D5430-13 4-Point Digital Grading & Quality Analytics Engine**:
  - Physical conversion via configurable `pixels_per_inch` (default `25.4`) and `fabric_width_inches` (default `60.0`).
  - Size-based defect points from `max(width_in, height_in)`: `<=3.0 in` = 1 pt, `>3.0–6.0 in` = 2 pts, `>6.0–9.0 in` = 3 pts, `>9.0 in` = 4 pts; **Hole rule**: `<=1.0 in` = 2 pts, `>1.0 in` = 4 pts (with `1e-9` float tolerance at exact inch boundaries).
  - **Max 4 Points Per Frame / Linear Yard cap** (`capped_penalty_points`) plus **100 sq. yds normalization**: `(capped_penalty_points * 3600) / (inspected_length_inches * fabric_width_inches)`.
  - **Buyer strictness presets**: `standard` (`0–20` A, `21–40` B, `>40` C) and `export_strict` (`0–12` A, `13–28` B, `>28` C), plus `POST /recalculate-grade` (`/api/recalculate-grade`) for false-positive dismissal/restoration.
  - **Confidence-weighted review flag** (`needs_review: true` for `< 0.45`), **Clean Yield %** (image 100%/0%; video clean-frame ratio), and **Recurring X-Track Alignment Warning** (`±5%` normalized X tolerance across `>=2` active defects).
- Implemented `backend/app/services/baseline_service.py` + `GET/POST /baseline/golden` (`/api/baseline/golden`) using OpenCV 32-bin normalized grayscale histogram, Laplacian variance, and Canny edge density on canonical `256×256` frames, computing `baseline_similarity_score` (`0–100%`) and `weave_deviation_flag` during `/api/analyze`.
- Implemented `backend/app/core/security.py` (`X-User-Role: operator` default or `manager`, returning `403 Forbidden` on unauthorized manager actions: Golden Sample registration, Grade-C escalation acknowledgement at `POST /alerts/acknowledge`, threshold overrides at `POST/PUT /grading/thresholds`, and manager-signed certificates) and `backend/app/services/report_service.py` (`POST /report/certificate` compiling structured Roll Quality Certificates).
- Preserved backward compatibility with untouched `frontend/lib/analysis.ts` (`policy: "demo-v1"` and `provisional: true` retained alongside `grading_standard: "ASTM D5430-13"` and enriched fields).
- Honest cautions: `X-User-Role` is a header-based demo RBAC guard rather than cryptographic JWT authentication; Golden Sample and threshold overrides are JSON-file/in-memory rather than PostgreSQL/MongoDB; default `25.4 px/in` scale requires physical camera calibration before commercial roll certification.
- Verification: `ruff check` (`All checks passed!`), Black-compatible `ruff format --check`, `pip check` (`No broken requirements found`), and `pytest` (`32 passed, 3 skipped`) all passed cleanly. (Note: on this Windows 11 Python 3.13 host, Windows Application Control blocks Black's compiled mypyc `handle_ipynb_magics` `.pyd` extension, so Black-compatible `ruff format` was used locally while CI on Ubuntu runs `black --check .`.)

## 2026-09-13 — Verified end-to-end local demo

### Built and decisions

- Added `backend/app/schemas/analysis.py`, `app/services/analysis_service.py`,
  `app/api/analyze.py`; implemented `grading_engine.py` and registered the router
  plus CORS in `app/main.py`. Health payload remains unchanged.
- `grade_roll` validates detector-shaped class/confidence/xyxy observations,
  returns total_points, grade, defect_count, per-class count/points, policy and
  provisional flag. **Placeholder demo-v1** points: weave_error/crease=1;
  stain/foreign_object/pattern_break=2; unmapped reserved buckets=3;
  hole/edge_damage=4. Raw total **A 0–4, B 5–9, C 10–19, D ≥20**.
  Confidence is not severity, boxes are not physical measurements and video
  observations are not deduplicated. This does not implement a textile standard.
- API accepts multipart `file` at `POST /api/analyze`. Response includes scored
  `detections` (class_id/name, confidence, original-pixel xyxy, frame/time where
  applicable), total/grade/count/class breakdown, analysis_id/media_type,
  annotated_url, model_sha256, frames_processed, counting_basis, policy and warnings.
  `GET /api/results/{id}/annotated.png|annotated.webm` serves only completed output,
  not raw uploads/logs/weights. See `Demo.md` for complete error/limit contract.
- Added private `ai/inference/analyze_upload.py`; calls the existing image/video
  functions using the AI venv. Extended video output with VP8/WebM and runtime
  frame/pixel limits; retained existing CLI codecs and no-overwrite checks.
- Limits: 25 MiB; image 16 MP; video 30 seconds/300 frames/1080p pixel budget;
  5,000 video observations; one analysis per backend process; worker timeout
  120 seconds, browser timeout 150 seconds. No queue/auth/database introduced.
  Failed and successful local artifacts are retained under ignored `artifacts/demo`;
  retention automation and production ingress protections remain absent.
- Replaced only the root page with upload, actual annotation, evidence table,
  class counts, grade and honest busy/empty/error states. Existing scaffold routes
  remain untouched and unlinked; no multi-page navigation was added.
  Browser fetch uses `NEXT_PUBLIC_API_URL`; optional frontend env template added.
- Updated all six living docs, README/model card and env comments; added `Demo.md`
  as the exact two-terminal runbook. No dependency install/version change, training,
  dataset mutation, commit, push or protected-branch/settings change.

### Verification and fixes

- Real checkpoint tests and browser requests used the unchanged v2 SHA-256
  `d13aa10c5d724a8e5b431855ff241b4bd3dbf4ce17fb1f26cdb95e1939b8e376`.
- Real TILDA validation image `tilda_400_3bbae27482699754e661.jpg`: one stain,
  confidence ~0.91234, 2 provisional points/A; the browser displayed the matching
  box/label, confidence table and grade via actual FastAPI fetch/CORS.
- Real-image validation slideshow: 28 frames, 640×640, 4 FPS; 26 observations,
  52 points/D. Browser decoded and played the generated 7-second WebM to the end
  without a media error; inspected hole and pattern_break boxes/labels. This is
  a smoke test on repeated real validation images, not factory footage, a fresh
  held-out accuracy evaluation, or an independent physical-roll grade.
- Browser corrupt `.jpg` upload returned a readable rejection and re-enabled
  controls; no local path/traceback was exposed. Added a real-worker rejection test.
- Fixed initial pytest temp-directory permission errors by choosing a unique
  workspace `--basetemp`, not by weakening tests. Fixed Next lint's internal-link
  requirement. Next dev generated two new nested agent-rule files; removed only
  those tool-generated files and set `agentRules: false`, preserving root AGENTS.
- Frontend lint, TypeScript/production build and two parser tests passed locally
  under Node 24.18.0. Repository/CI baseline remains Node 22; no claim of a new
  hosted CI run. Existing five inference boundary/IO regression tests passed.
- Final backend suite: **24 passed** with `FABRIX_REAL_TESTS=1` (real image,
  real video and corrupt-image rejection included). Default CI mode has 21 fast
  tests and three explicit integration skips because weights/data/AI venv are
  ignored. Ruff and Black passed (32 backend files); both environments' `pip check`
  passed. Shared worker/video files passed Ruff; five inference regression tests
  and two frontend parser tests passed. Final frontend lint/build passed.
- Black's default multiprocessing invocation stalled locally; cancelled that
  invocation and reran successfully with `BLACK_NUM_WORKERS=1` and workspace
  cache. Runbook records these settings. A proposed Node default-module CLI flag
  was unsupported by this installed runtime; removed it from the runbook and
  reran the parser tests successfully. The original module-type inference notice
  is non-failing and documented, not hidden or solved by changing package semantics.
- `git diff --check` passed; only normal Windows LF/CRLF conversion notices were
  emitted. Model SHA-256 is unchanged. Work remains uncommitted on
  `features/zarwan`; no CI/branch protection settings were changed or hosted run
  claimed. Two tool-generated nested instruction files were the only removed
  files; they were not pre-existing user data and Next can regenerate them if
  automatic rule generation is re-enabled.

### Remaining scope

Review this uncommitted feature-branch diff and rehearse the local demo. Scoring
still needs named-standard/buyer validation, physical measurement and temporal
deduplication before real roll claims. Authentication/RBAC, live ROI/camera,
persistence, fused AI/heatmaps, alerts/reports and hardened deployment remain
pending. V2 rare-class/provenance limitations are unchanged. GitHub required-check
ruleset configuration remains manual and was not inspected or modified here.

Do not start unrelated feature implementation merely because placeholder modules exist.

## Initial dataset preparation (2026-09-05, pre-tiling baseline)

The counts and AITEX full-strip limitations in this historical record describe
the initial build. The subsequent AITEX-only tiling entry below supersedes them;
the other four sources' processing is unchanged.

- The earlier blocked inspection did not write a manifest. This session resumed under explicit user rules permitting researched mappings, named fallback buckets, academic preprocessing despite missing bundled licenses, actual rmshashi folder labels, AITEX multi-mask OR/classification-only exceptions, and ZJU anomaly-only scope.
- **Resolved via documented dataset research:** AITEX code names come from the original Silvestre-Blanes et al. paper, Table 1. Project merges codes 002 broken_end, 006 broken_yarn, 010 broken_pick, 016 weft_curling, 019 fuzzy_ball, 025 warp_ball, 027 knots, 030 nep and 036 weft_crack into weave_error; 022 cut_selvage becomes edge_damage; 023 crease stays crease; 029 contamination becomes foreign_object. Research establishes the original names; broad merges are project decisions, not claims from the paper.
- **Resolved via documented dataset research:** TILDA-400 publisher IDs 0 hole, 1 foreign object/contamination, 2 oil stain, 3 thread-related defect map to hole, foreign_object, stain, weave_error. The publisher describes these names as an interpretation of original error codes, not an authoritative German class dictionary. Actual local input is 400 full-size 768x512 images, 100 per class, not 64x64 patches or a five-class normal-heavy dataset. Thus stain has 100 source examples.
- **User-resolved folder taxonomy:** rmshashi hole and captured/Hole merge into hole; horizontal, verticle and captured/Lines merge into weave_error. Normalize the source label verticle to vertical without renaming raw paths. No normal or stain source class exists. Full-image boxes are explicitly weak supervision. Captured/top-level overlap remains a caution, not an assumption of independence.
- **Track scope:** ZJU's 94,833 images are binary anomaly data only, excluded from semantic detector and classifier manifests. Normal-only train lists support future autoencoder training. MVTec carpet/grid subtypes all map to pattern_break as a coarse texture-anomaly proxy while preserving their actual subtype; this is not a claim that metal/glue/cuts are physically equivalent.
- **Unmapped/bucketed:** zero observed AITEX/TILDA samples. Stable IDs 7/8 reserve aitex_unmapped/tilda_unmapped for future unknown codes. Full source URLs, names, counts and rights evidence are in `ai/datasets/README.md`. Missing bundled rmshashi/AITEX/TILDA licenses are recorded gaps; proceed under Zarwan's explicit academic-use vetting, without asserting commercial rights or inventing download versions.
- Complete input audit decoded and hashed 96,885 images. It found 13 exact duplicate pairs, all rmshashi, with no label conflicts; duplicate groups share splits.
- Technical corrections: fixed the CLI's dataset-root path; OR-combined multiple AITEX masks for 0044_019_04 and 0097_030_03 before component extraction; treated the all-zero 0106_010_03 mask like known maskless 0100_025_08 (two weave_error classification-only positives, excluded from detection); clipped two TILDA decimal-rounding edge overshoots under 0.001 pixel.
- Visual review found truncated TILDA thread boxes and one plausible boundary-hole box absent from its mask. Reconciliation conservatively expands boxes to their linked mask regions, adds uncovered mask components using the sole image class, and retains unmasked supplied boxes. Raw annotations and their hashes are preserved.
- TILDA reconciliation expanded 245 boxes, added two uncovered components and preserved one supplied box without mask overlap. Its 514 original supplied boxes become 516 reconciled boxes, with originals and repair metadata retained.
- Full-output verification initially exposed 23 masks erased by nearest-neighbor downsampling. Area-occupancy downsampling now preserves thin positive masks, with a single-pixel regression test; the final complete recheck reports **zero erased masks**. Exact subpixel boxes are retained (89 boxes have a dimension below one pixel). This fixes annotation loss, not image-resolution loss. Ultralytics config-directory fallback was also corrected so tool caches stay under ignored processed/_toolcache.
- **Measured final outputs:** 156,305 images = 96,885 originals + 59,420 train-only augmented copies. Semantic detector train/val/test: 4,159/204/206; ZJU anomaly: 132,766/9,484/9,484; classification-only: 2/0/0. Generated artifacts occupy approximately 20.88 GB logical size (including masks, labels and manifests). Per-source totals: rmshashi 1,425; AITEX 464; TILDA 1,120; MVTec 1,562; ZJU 151,734. Per-class/per-split tables live in the dataset README and verification.json.
- Implemented `build_dataset.py`, nine regression tests, `inspect_annotations.py`, and `verify_ultralytics.py`. The builder preserves source hashes, coordinates, original labels, native split metadata and augmentation parent/seed lineage. Seed 42, source-image 80/10/10 with grouped decoded duplicates, and train-only augmentation. Custom splits replace native benchmark splits; no official benchmark or unseen-roll claim is justified.
- **Verification passed:** all 156,305 output images independently decoded; matching labels/masks, class ranges, nonempty positive splits, mask/box geometry, exact source accounting and no held-out augmentation checked. Zero cross-split parent or decoded-source hash overlap. Actual Ultralytics YOLOv8 architecture and both YAMLs load; its loader scans all 4,569 semantic images (4,006 boxes) plus 16 binary ZJU examples per split without image rejection or box loss, returning 3x640x640 tensors. The full ZJU population is covered by the independent verifier, not by the bounded loader smoke test.
- Visually inspected five seeded positive originals per source (25 total) and their contact sheets. TILDA/MVTec/ZJU boxes align with visible annotations. AITEX boxes align with source masks but defects often lose visible detail at 640x40 content resolution. rmshashi's weak boxes and mixed dark photos/binary-looking renditions require caution. Strong-label-only lists and classification/normal-only manifests are provided; no model training ran.
- Nine unit tests, Ruff, Black --check and AI pip check pass. No dependencies changed. Backend/frontend CI was not rerun or expanded: AI regression tests and dataset loading are local checks, not part of the existing two GitHub jobs. No remote CI/protection-state claim is made.
- Updated dataset README, Memory, Phases, Architecture, PRD and root README. Rules and Design were reviewed and remain applicable without changes. Only scoped dataset-audit/offline-preparation checkboxes are complete; missing license/version archival, stronger evaluation policy, live ROI, training and all remaining product work stay open. Remained on features/zarwan; raw/generated files are ignored and untracked; no staging, commits, pushes, protected branch or ruleset changes.

## AITEX-only tiling follow-up (2026-09-05)

- User requested AITEX-specific rebuilding without changing the other four sources. Read Memory/Rules/Phases and inspected the existing dirty feature worktree; preserved all previous session changes. No dependencies, taxonomy mappings, raw files, other-source conversion/augmentation logic, or split assignments changed.
- Use 256x256 native square crops at stride 192 (25% overlap), with a right-edge-anchored final crop where needed. Resize each crop to 640x640: native pixels scale by 2.5 rather than the old full-strip 0.15625, preserving 16 times the linear detail for 4096-wide strips without inventing new native resolution.
- OR original masks, crop them, and derive tight connected-component boxes in local tile coordinates before YOLO normalization. Retain every foreground-bearing tile, including clipped boundary defects and single-pixel regions. Independent checks compare saved labels/masks to the raw crop and verify full source-mask coverage.
- Fix source splits before tile selection. Tile IDs, parent IDs/pixel hashes, native crop windows, actual tile class, source class, transforms and augmentation seed/policy are recorded. All overlapping crops/copies inherit their parent split. Unknown-localization positives 0100_025_08 and 0106_010_03 remain whole-strip classification-only; their unknown defect positions cannot justify positive or negative tile labels.
- Sample at most floor(positive tiles / 4) background tiles per split, seeded and round-robin across eligible strips; no background augmentation. Candidates may come from normal strips or mask-empty regions of localized defective strips. Background output class is normal, not the defective parent's class. Discard remaining empty tiles explicitly; 104 normal strips contribute no selected tiles but remain audited.
- Actual selection: 5,144 candidates -> 241 positive tiles + 59 sampled backgrounds; 4,844 empty candidates discarded. Train/val/test positives 194/25/22; backgrounds 48/6/5. Positive train copies: 228. A boundary regression exposed rotation erasing a small edge defect; an AITEX-only deterministic flip/brightness fallback omits rotation when a labeled mask region is lost. Two actual copies used this fallback.
- **AITEX output counts:** 470/31/27 detector images across train/val/test = 528, plus two classification-only train strips = 530. Detector class totals: weave_error 394, edge_damage 39, crease 28, foreign_object 8, normal 59. Per-split tables and selection details are in `ai/datasets/README.md` and ignored `aitex-tiling.json`.
- **Combined active dataset:** 156,371 outputs = 96,940 unaugmented images/selected tiles + 59,431 train-only copies. Semantic detector splits 4,217/210/208; ZJU remains 132,766/9,484/9,484; classification-only remains 2/0/0. Source audit count stays 96,885; selected tile count is not an independent source-image count.
- `build_dataset.py --rebuild-aitex` stages and validates only AITEX, reuses existing source splits/augmentation quotas, checks raw-image/pixel/annotation hashes, and replaces only its generated files. Previous 464 AITEX outputs and associated manifests are recoverable in ignored `processed/_aitex_rebuild_td4qntsj/previous/`, outside active YOLO paths. No data was deleted. Before/after non-AITEX manifest records, file sizes and modification times matched for all 155,841 other-source output images and their labels/masks; the combined fingerprint is in `aitex-tiling.json` (this is not a full payload-content hash).
- AITEX staging and source-mask geometry verification passed for all 530 outputs: zero subpixel boxes and zero erased positive masks. Twelve regression tests pass, covering full strip/end coverage, clipped boxes, preserved tile-parent/split lineage, seeded repeatability, capped unaugmented normal selection and rotation fallback. Ruff, Black --check and AI pip check pass.
- Ultralytics loads the updated semantic YAML: all 4,635 images and 4,289 boxes accepted, with 640x640 tensors; binary ZJU loader smoke checks still pass. Five new seeded AITEX positives were visually inspected in `_sanity_check/aitex_contact.jpg`, with visible retained texture and boxes aligned to cropped annotations. The complete combined-output recheck **passed for all 156,371 images**, including labels/masks, expected file pairs, selected-tile accounting, source-mask coverage and split isolation. Zero erased positive masks or cross-split parent/decoded-source hash overlap. AITEX has zero subpixel boxes; eight pre-existing TILDA subpixel boxes remain flagged and unchanged, outside this task's scope.
- Updated dataset README, Memory, Phases and Architecture; the initial build entry is retained as explicitly historical. Current output-manifest SHA-256: `7a76dd4dc39001abaebe1af3eb33cfbad515696ae5a26e252b12a883aea9c961`; source-manifest SHA-256: `f506875447ad41fe8c7f6539a2677c25baae67ec8bfbd7fa7b3e9d78671bf373`. Final diff/ignore checks passed. Remained on `features/zarwan`; no staging, commit, push, branch-protection change, or model training. Raw/generated payloads and the previous-output archive are Git-ignored and untracked.
- Tiling is not a measured accuracy improvement. Overlap produces correlated samples; curated negative sampling changes prevalence; held-out rare classes still come from very few independent strips. Define the strong-label baseline, inference-time tiling/merge policy and source-level evaluation before training claims. Live ROI integration and trained models remain unimplemented. This task does not change backend/frontend CI or resolve manual GitHub required-check configuration.

## 2026-09-05 — Disclosed synthetic scarcity mitigation

- Implemented `synthetic_defects.py` under Zarwan's explicit authorization. This is a post-build extension, not a change to any raw dataset's processing logic. Creases use thin curved dark folds with ridge/shadow; edge_damage uses jagged/frayed border cutaways; foreign_object uses irregular contrasting debris or stray threads. These are procedural appearance proxies, not physical simulations or new real observations.
- Selected 390 distinct original, non-augmented, unpadded ZJU normal **training** backgrounds. Parent/source-pixel hashes cannot overlap held-out splits. Hash partitions, seed 42, generator version/code fingerprint and background SHA-256 make recipes reproducible and quota growth stable. Native ZJU images and binary labels remain unchanged; the permitted semantic exception is only the new tagged derivatives, whose class is defined by insertion.
- Added 176 crease, 164 edge_damage and 50 foreign_object images. Non-synthetic train counts were 24/36/328 respectively; combined counts are now **200/200/378**. Those existing counts include ordinary augmentation/tiles, not independent real defects. Foreign_object was already above 200: its 50 additions are a disclosed variation experiment, not a claim of an unmet numerical target.
- Current active outputs: **156,761 = 96,940 unaugmented images/selected tiles + 59,431 ordinary augmentations + 390 synthetic derivatives**. Semantic detector splits are **4,607/210/208** (5,025 total); ZJU anomaly remains **132,766/9,484/9,484**, classification-only **2/0/0**. Source audit remains 96,885. No synthetic sample enters val/test.
- Lossless PNG output, exact changed-pixel support masks and tight normalized YOLO boxes are generated together. Every image/label/mask basename starts `synthetic_`; manifest rows carry `synthetic: true`, `source: synthetic`, `annotation_kind: synthetic_mask`, seed/recipe/index, original parent/raw reference and background path/hash. Training pixels contain no text or watermark. The new synthetic-only manifest/list and real-only train list support explicit selection; `strong_train.txt` stays real-only. Classifier train metadata also carries synthetic flags.
- Default CLI targets 200 total train images with a minimum of 50 synthetic per requested class; per-class absolute quotas, seed/background source/output and preview/verify modes are configurable. Matching reruns verify without writes; quotas may grow, while decreases or changed base/recipe fingerprints are refused. Base build/refresh commands now refuse rebuilding underneath an existing synthetic layer; rebuild into a fresh output directory instead. Prior manifests are recoverable under ignored `processed/_synthetic_stage_c4ekr5e6/previous/`.
- Generation verified every synthetic output by seeded pixel-exact reproduction, unchanged pixels outside insertion support, matching masks/boxes and background provenance. Real records and all real payload size/mtime fingerprints matched before/after; every held-out image/label/mask's content SHA-256 and directory inventory also matched. Current manifest SHA-256: `7fafc0c358d2e11fd1b5e134181f5d2586639ee7a9a4ee02cc07b478617db82e`; source-manifest SHA-256 remains `f506875447ad41fe8c7f6539a2677c25baae67ec8bfbd7fa7b3e9d78671bf373`.
- Verification scope at that date was explicit: `synthetic-verification.json` reported the new layer plus preservation checks; `verification.json` still represented the earlier complete decode of the 156,371-image real baseline. The entire unchanged ZJU population was not decoded again in that task. The 2026-09-12 full verification below supersedes that report. Config `real_manifest_sha256` hashes normalized JSONL records rather than platform-specific line-ending bytes.
- All **19 preprocessing tests** pass, including train-only eligibility, held-out hash rejection, exact mask/box geometry, border placement, deterministic/disjoint recipes, idempotence, grow-only quotas, tamper rejection and rebuild guard. Ruff, Black (8 files) and AI `pip check` pass. Black used the documented writable local cache workaround; no dependencies changed. Nine examples (three per class) were visually inspected as background/generated/annotated comparisons.
- Follow-up validation passed: independent `--verify` checked all 390 synthetic outputs; identical default generation verified and reported no files changed. Manifest audit confirmed byte-hash-stable source manifest, identical real record values/order, zero cross-split parent/source-pixel hash overlap and exact semantic file inventory. Ultralytics accepted all **5,025 semantic images / 4,679 boxes** (train 4,607/4,342, val 210/173, test 208/164) and the existing 16-image-per-split anomaly smoke sample, with 3x640x640 tensors. Valid held-out loader caches were reused; this is not a fresh full decode or training run. Train selection lists contain 4,217 non-synthetic detector images, 2,924 strong real-only images, 390 synthetic images and 4,609 classifier rows (including two classification-only positives).
- Updated dataset README, Architecture, PRD and Phases to disclose provenance, the native-ZJU/derived-image distinction and limitations. Synthetic-dominant rare classes, appearance/domain bias, border shortcuts (image border is not verified fabric selvage), near-duplicate/roll-level uncertainty and only one real crease/edge_damage example per held-out split remain serious evaluation limitations. No training or accuracy benefit is claimed. Next: real-only baseline versus a controlled synthetic ablation, with identical real validation/test sets and transparent per-class reporting.
- Work stayed on `features/zarwan`; no commit, push, protected-branch or ruleset change. Generated data and backup manifests remain ignored. Existing backend/frontend CI does not exercise these offline AI tests; local validation is not a new GitHub CI result.

## 2026-09-10 — Colab YOLOv8n baseline notebook authored (not trained)

- Created `ai/training/colab_train_yolo.ipynb` from scratch with the nine requested cells: usage, Drive mount, pinned pip installation, editable ZIP extraction, semantic YAML/count validation, pretrained fine-tuning, validation metrics, Drive export, dated limitations. All code cells have null execution counts and no saved outputs. The GPU runtime is suggested in notebook metadata and explicitly checked before training.
- The initially clean checkout was on `features/kaynat`; both feature branches pointed to `06c55d4`. Switched to the existing requested `features/zarwan` before editing. No commit, push, protected-branch or ruleset changes.
- Colab installs standard `ultralytics==8.4.133` and `PyYAML==6.0.3` with pip, using the same Ultralytics core version as the local headless distribution. Confirmed distribution purpose via PyPI/installed metadata and training/metric API via official docs/installed source. Do not install the local AI requirements over Colab's CUDA torch/torchvision; record actual runtime versions and refuse CPU fallback. No local dependencies were installed/changed.
- ZIP input defaults to `/content/drive/MyDrive/FabriX-QA/processed.zip`, extraction to `/content/dataset`. Supports flat or `processed/`-wrapped archives, rejects traversal/symlinks/duplicate members, checks free space, excludes preprocessing backup/cache folders, and refuses merging into a nonempty extraction. Include `manifest.jsonl` with semantic images/labels/YAML for provenance checks. Native ZJU/anomaly YAML is not selected for detector training.
- Preflight reads actual image inventories and normalized YOLO labels, checks class/box ranges, label pairs, manifest agreement, parent/hash split isolation and synthetic/augmented held-out exclusion. Prints original YAML, per-class image counts (not box counts), synthetic counts and manifest hash. Writes a separate Colab runtime YAML with a corrected absolute path; source YAML/data are unchanged. Preserves the real taxonomy: nine IDs, seven populated defects and two empty reserved buckets; normal is background, not an eighth defect class.
- Defaults: **COCO-pretrained `yolov8n.pt`**, 80 epochs, patience 15, batch 8 (lower to 4 on OOM), 640px, CUDA device 0, seed 42, AdamW at 0.001 with warmup/cosine schedule, modest brightness/saturation/flips, no mosaic/mixup/rotation/crop-style spatial transforms. These are conservative starting settings, not measured optimal hyperparameters. Baseline v1 deliberately uses all semantic train data, including synthetic and weak rmshashi labels; it is not the deferred strong-label-only baseline.
- Run-specific checkpoints/logs persist on Drive during training, and the final cell copies best.pt to `/content/drive/MyDrive/FabriX-QA/best.pt` with SHA-256 verification and preservation of any previous top-level checkpoint. Unique run folders retain runtime/config/dataset/pretrained/checkpoint hashes, pip freeze, curves and validation JSON. Final metrics reload best.pt, use **val only**, print mAP@0.5/mAP@0.5:0.95 and correctly indexed per-class P/R/AP; absent classes are N/A, not invented scores. No test inference occurs.
- Kept `train_yolo.py` comment-only and pointed it to the notebook; duplicating training logic without a requested local runner would risk configuration drift. All **five offline notebook/helper tests pass**, covering notebook schema/order/empty outputs/syntax, safe ZIP extraction, counts/provenance guards, per-class metric indexing/N/A and previous-checkpoint-preserving export with small fixtures. Ruff and Black checks pass, including formatting checks of all seven Python cells. The actual local preflight passed: **4,607/210/208** detector images, **390/0/0** synthetic images; the notebook records the output-manifest snapshot hash (currently `7fafc0c358d2e11fd1b5e134181f5d2586639ee7a9a4ee02cc07b478617db82e`). Local preflight wrote only a temporary runtime YAML, not dataset files. Fixture metrics/checkpoints are test inputs, not measured training results or real model weights.
- **Manual verification remains:** no Colab session, Drive authorization, pip installation in Colab, pretrained download, GPU training, final metrics or real checkpoint export was run here. Zarwan must execute the notebook and report results/failures; only then record trained-baseline outcomes and consider the training checkbox. Dataset date in the notebook is 2026-09-10; actual documented build is 2026-09-05 and its printed manifest hash identifies the uploaded snapshot. Rare independent crease/edge_damage coverage, limited foreign_object source coverage, synthetic bias and weak localization remain explicit limitations.
- Updated Phases, Architecture and dataset README for the notebook handoff. Product PRD/Rules/Design remain applicable without changes. Existing backend/frontend CI was not changed or run; these offline checks are not a Colab/GPU or remote CI result.

## 2026-09-12 — Baseline v1 report and v2 preparation

- **User-reported, not independently verified:** validation mAP50 0.644, mAP50-95 0.440; epoch 28 reported as best, 43 total epochs run with patience 15 (distinguish best epoch from final stop). Class mAP50: stain 0.957, foreign_object 0.824, hole 0.778, crease 0.665, pattern_break 0.663, weave_error 0.568, edge_damage 0.055 with reported zero recall. Infinite box loss reported at epochs 20, 28, 31, 35, 38–43. No raw results log, actual Colab runtime versions or failing checkpoint/batch was supplied; no fabricated artifact hashes or confirmed loss cause are inferred from this summary.
- The user fixed the extraction and run-metadata ZIP variable references manually in Colab. The checked-in notebook still consistently used the older bare `DATASET_ZIP` name, including its definition. Standardized **all five occurrences** (definition, extraction, run metadata, instructions and error message) to the requested `DATASET_ZIP_PATH`, rather than assuming the repo definition already had the suffix. Added a whole-notebook regression check. Run names/metadata/date now identify a **v2 candidate**; warnings make clear that loss stability is unresolved. No AMP, optimizer, learning-rate or package changes were guessed.
- **Edge diagnosis:** visually compared five fixed synthetic v1 images with five unaugmented AITEX training tiles. Old notches are thin, repetitive sawteeth anchored strictly to the image border, unlike the short inward cuts present in real training labels. This is a plausible domain/position shortcut, not proof of the model's failure cause. A concrete generator flaw was identified: contrast and fiber colors were sampled from the top border before rotating the overlay onto another destination, so visibility could be based on unrelated fabric pixels.
- **Edge code revision:** `render_edge_v2` selects orientation before destination-region color sampling, generates coherent tapered notches or inward near-edge cuts, uses approximately 100 levels of luminance contrast, a narrow worn rim and short fibers, and derives labels from exact changed pixels. Recipe probabilities are 30% border notch / 70% inward cut. Keep 164 synthetic edge images (200 total edge train images); do not increase synthetic dominance without evidence. Crease/foreign_object rendering, existing backgrounds, source-parent/split assignments and real annotations remain unchanged. The images remain procedural proxies, not proven textile realism or measured recall gains.
- `refresh_synthetic_edge.py` provides explicit staged, recoverable v1-to-v2 replacement. It verifies legacy samples, stages new image/mask/box triples, confines all move targets, archives old payloads/manifests, checks all non-edge records/payload metadata and held-out content hashes, and updates synthetic provenance/config fingerprints. Family version remains stable for unrelated class seeds; edge rows explicitly carry recipe revision 2. A forced-failure regression confirmed rollback restores payload bytes and the original manifest. Preview evidence is under `_sanity_check/edge_real_train_review.jpg`, `edge_v1_review.jpg`, and `edge_v2_comparison.jpg`; no held-out appearance was used to tune the recipe.
- **Loss investigation: genuinely inconclusive.** `audit_yolo_labels.py` scans every semantic label, checking finite values, class IDs, normalized centers/sizes and box corners. Before regeneration, all **5,025 files / 4,679 boxes** pass. Eight known TILDA train boxes have positive subpixel dimensions (~0.8333 × 0.8340px minimum); no AITEX or synthetic boxes are degenerate. The audit initially included classification-only manifest entries outside its labels/ scope, causing two false missing-file warnings; fixed the auditor's subset selection, not dataset labels. No boxes were silently dropped/enlarged or source conversion logic changed.
- CPU float32 CIoU forward/backward on **all 4,342 train boxes**, strides 8/16/32, and three controlled finite prediction offsets remained finite (`_sanity_check/box_loss_probe.json`). This does not reproduce actual model activations, assignment, optimizer/AMP state or the Colab failing batch. Official PyTorch AMP troubleshooting supports float32 isolation as a diagnostic; it does not establish AMP as this run's cause. References and scoped conclusions are in the dataset README. Requested `run_metadata.json`, `pip-freeze.txt`, `args.yaml`, `results.csv`, and eventual checkpoint/failing-batch evidence for further diagnosis. No local GPU is available.
- **Model status:** v1 best.pt remains on the user's Drive, not in this repo or locally inspected. Preserve it as historical evidence; it should be superseded by v2 only once fixes and finite-loss retraining are confirmed. A valid dataset alone does not certify training stability. Real-only/strong-label ablations, independent-source evaluation and final-test protocol remain open.
- **Migration completed:** replaced exactly 164 synthetic edge image/mask/label triples (53 border notches, 111 inward cuts). Every other manifest record is identical; all 156,597 non-edge outputs retain matching size/mtime snapshots, and all held-out image/label/mask contents retain matching hashes. Old payloads and metadata remain recoverable under ignored `processed/_edge_v2_d5g8byof/previous/`. Current manifest SHA-256: `160705b5c2ba87051dbb2600f8db2d8f2863326575ed3847814195352d29705a`; source manifest unchanged. Actual post-migration synthetic contact images were inspected and labels align with the inserted regions.
- **Post-change checks:** all 5,025 semantic label files / 4,679 boxes pass the exhaustive geometry audit; all nine bounded CPU CIoU probe combinations remain finite. Ultralytics accepts every semantic image/box with a rebuilt train cache, and the existing 16-image-per-split binary loader smoke check passes. Notebook preflight passes against the revised manifest; no Colab training was executed locally.
- **Code verification:** 23 preprocessing and six notebook tests pass through the AI environment's standard-library `unittest` runner. An attempted pytest invocation found pytest absent from that environment; no dependency was added because these tests use unittest. Ruff passes; Black checks all 15 Python files plus an explicit formatting check of all seven notebook code cells (the Black CLI skips notebooks without its optional Jupyter extras). AI `pip check` passes. Backend, frontend and CI configuration were not changed or rerun in this AI-only task.
- **Full end-to-end verification passed:** `build_dataset.py --verify` independently decoded all **156,761 outputs**, including all unchanged ZJU images, and verified labels/masks, file inventory, source accounting, AITEX source-mask coverage and split isolation. Current `verification.json` now covers the combined real-plus-synthetic dataset and matches manifest `160705b5c2ba87051dbb2600f8db2d8f2863326575ed3847814195352d29705a`. Zero erased masks or cross-split parent/source-pixel overlap; only the eight documented positive TILDA subpixel boxes remain. Counts are unchanged: semantic train/val/test **4,607/210/208**, anomaly **132,766/9,484/9,484**, plus two classification-only train strips.
- **Handoff:** data and notebook are ready for a diagnostic v2 Colab run using a newly uploaded ZIP and fresh extraction, not certified stable training. No ZIP, GPU run or replacement checkpoint was produced here. Inspect v1 artifacts and isolate the nonfinite loss before accepting v2 as the replacement model. Remained on `features/zarwan`; no commit, push, protected-branch or ruleset change. Generated data, review images and recovery archives remain Git-ignored.

## 2026-09-13 — Supplied baseline v2 adopted and prototype inference verified

- Read Memory/Rules/Phases and relevant architecture/product/design guidance. Stayed on dirty `features/zarwan`, preserving the prior dataset/notebook changes and user-supplied report/checkpoint. `run_detection.py` did not exist (not merely a placeholder); created it. Existing `defect_detector.py` remains the future fused-pipeline placeholder, not a competing pretrained detector.
- **Training complete for the prototype:** adopted Zarwan's supplied `ai/models/best.pt` as the model going forward. SHA-256 `d13aa10c5d724a8e5b431855ff241b4bd3dbf4ce17fb1f26cdb95e1939b8e376`; 6,252,970 bytes. Embedded checkpoint timestamp 2026-09-12T20:28:14.397488+00:00 (2026-09-13 PKT), Ultralytics 8.4.133, YOLOv8n, exact nine requested class IDs/names. Model weights were read, not modified or committed.
- **Exact supplied val results:** mAP50 **0.7397368457536011**, mAP50-95 **0.46414946906810284**. AP50: hole 0.8712318181290445; weave_error 0.6731388390517081; stain 0.9608333333333333; foreign_object 0.7993684210526317; crease 0.665; edge_damage 0.495; pattern_break 0.7135855087084896. IDs 7/8 have no data and N/A metrics, not zero measured accuracy. JSON takes precedence over rounded chat values; it was not changed. These are supplied validation results, not locally rerun full mAP.
- **Provenance cautions:** checkpoint run name still says `baseline_v1_20260912T195035Z_b9c437aa`; v2 designation follows the user's explicit handoff. Embedded metrics 0.73909/0.4638 differ slightly from the separate JSON; no explanation is invented. Intended dataset is the 2026-09-12 edge-revision-2 manifest `160705b5c2ba87051dbb2600f8db2d8f2863326575ed3847814195352d29705a`, but the checkpoint/report do not embed that hash. `run_metadata.json` remains needed to verify actual training ZIP lineage. Stripped epoch -1 is not a completed-epoch count. AMP remains enabled in saved configuration; finite validation metrics/inference do not prove every training loss was finite. Prototype adoption is not a claim that the historical loss cause was fixed.
- **Shared detector:** repository-relative best.pt default, no pretrained/network fallback, trusted local checkpoint requirement, exact taxonomy validation, default CPU/confidence 0.25/IoU 0.7, 640-square letterboxing and boxes in original input coordinates. Draw class/confidence overlays with OpenCV on frame copies; emit checkpoint hash and settings. `.env.example` now points its planned YOLO path to the same file; CLIs use explicit flags/defaults, not automatic .env loading.
- **File video:** load one detector, process every frame with bounded memory, preserve even frame dimensions/FPS, MP4/mp4v or AVI/MJPG, refuse overwrite/invalid timing/known truncation. Fully decode encoded frames before publishing; retain per-frame JSONL and summary alongside staged diagnostic artifacts. Audio, live cameras/reconnect, ROI/tiling, tracking, database/WebSocket integration and full fused inference contracts remain out of scope.
- **Real verification:** fixed first two strong real val examples per populated class, 14 images at confidence 0.25, produced 13 boxes. No raw source videos found; created an explicitly labeled 28-frame real-validation-image slideshow, then annotated it with the actual checkpoint: 26 boxes on 18 frames; all 28 output frames decode at 640x640/4 FPS. Not factory video or a speed benchmark. Inspected comparison sheet, native annotated images and decoded video frame: aligned hole/stain/foreign-object and some crease/pattern detections, with readable names/confidences. Also recorded misses/class confusion: both selected weave and edge samples missed at 0.25, one hole predicted as weave_error, one stain as foreign_object, overlapping crease predictions. Correct output geometry does not imply perfect predictions; no thresholds were tuned and no final-test samples were touched.
- **Known weakness:** edge AP50 0.495 and recall 0.5, based on only two val tiles from one source strip; both miss at the prototype inference threshold. Small sample size limits confidence, not proof of a sole causal explanation. Crease scarcity, correlated tiles, synthetic/domain bias and weak annotations remain. See model README for exact metric table, provenance, reproducible commands and limitations.
- Five new deterministic inference/IO tests pass, including missing checkpoint, taxonomy rejection, malformed/nonfinite inputs/predictions, overlay copy behavior, video timing/frame accounting and no-overwrite. Actual checkpoint verification is separate from mocked fixtures. AI pip check passes; no dependencies changed. Generated evidence is in ignored `artifacts/inference_v2/` (comparison.jpg, annotated.mp4, verification.json and decoded frames). No retraining, commit, push or branch/ruleset change.
- Final Ruff and Black checks pass for `ai/inference` and `edge` (seven Python files); `git diff --check` passes with only Windows line-ending notices. A direct image CLI run from outside the repo root loads the same checkpoint and detects the real TILDA stain at confidence 0.9123408198356628 (`artifacts/inference_v2/cli_real.png`); the direct video CLI import/argument path also works. An earlier CLI-only check used an already annotated image and is excluded from all real-sample counts/evaluation. Weights and supplied metrics JSON retain their hashes; metrics JSON SHA-256 is `a17919be8e186dc316ca4ff9f26fd1e8186a14c033bdb372c5f0c64a1946ed9e`. Existing backend/frontend CI, full preprocessing verification and GPU training were not rerun because their code/data were unchanged. Model card, Memory, Phases, Architecture, PRD, dataset/root READMEs and the example YOLO path reflect the prototype state; Rules and website Design remain applicable unchanged.

## Known issues and cautions

- GitHub branch-protection rulesets for `main` and `dev` still need to be updated manually in GitHub settings after this workflow is merged so that the exact `backend` and `frontend` checks are required. No ruleset settings were changed in this task.
- `frontend/package-lock.json` now captures the clean strict npm graph. Python direct requirements are exactly pinned, but a platform-specific transitive lock/constraints workflow remains a future tooling decision.
- ESLint 9.39.5 is already marked deprecated upstream, but `eslint-config-next` 16.3.3 currently has a transitive resolver that rejects ESLint 10. Re-evaluate this pin when Next.js updates that dependency.
- Frontend, backend, and AI dependencies are installed in their intended local environments. Docker images were not pulled; Docker Desktop's Linux daemon was not running during an attempted isolated Node 22 validation, so Node 22 was instead run directly through the downloaded `node@22` runtime.
- npm 11 emits a non-failing `allow-scripts` review notice for transitive package `unrs-resolver@1.12.2`; install, lint, and build still pass with zero reported vulnerabilities. Do not approve transitive install scripts without a separate supply-chain review.
- On this Codex desktop sandbox, Black's default user cache path is not writable and can stall `black.cache` import. Local validation succeeds by setting `BLACK_CACHE_DIR` to a writable temporary directory; GitHub Actions on Ubuntu is not affected.
- TestClient now uses the restored HTTPX2 pin without the deprecated HTTPX-fallback warning. Both distributions are expected in `backend/venv`: FastAPI-Mail 1.6.8 independently requires `httpx>=0.28.1`. Do not remove that transitive dependency to enforce HTTPX2-only installation.
- Docker Compose is a local-development scaffold, not production hardened.
- The applicable four-point standard, physical measurement method, grade thresholds, and yield-loss formula are unresolved and must not be fabricated.
- MongoDB media representation/retention and cross-store reconciliation are unresolved.
- Earlier 2024 scaffold code contained premature feature logic and undocumented dependencies. It was intentionally reset to placeholders on 2026-08-29; do not rely on its prior claims.

## Verification log

### 2026-08-29 foundation reconciliation

- Read the pre-existing Memory file before work.
- Confirmed the current feature branch and clean starting worktree.
- Queried official package registries for current pins and relevant compatibility constraints.
- Removed premature feature logic from backend, AI, edge, and shared frontend modules.
- Reconciled all six living documents to the real scaffold and requested scope.
- Confirmed all 35 required paths exist.
- Parsed frontend JSON configuration successfully.
- Compiled all backend, AI, and edge Python files with Python 3.12.13.
- Validated Docker Compose configuration with `.env.example`; Docker emitted only a host config-access warning and returned success.
- Resolved the complete backend requirements graph with pip on Python 3.12.
- Installed backend requirements in an isolated temporary virtual environment and passed a FastAPI `/health` smoke test; Starlette emitted a non-failing deprecation warning about the current TestClient/httpx adapter.
- Resolved the complete AI requirements graph with pip on Python 3.12, including torch 2.13.0 + torchvision 0.28.0 and the single headless OpenCV path. The large wheels were not installed.
- Generated `frontend/package-lock.json` with strict peer-dependency resolution and installed 396 packages.
- Passed `npm run lint` with zero warnings/errors.
- Passed `npm run build`; Next.js compiled, type-checked, and statically generated all placeholder routes.
- Passed `git diff --check` after removing Markdown trailing whitespace.

### 2026-08-30 agent entry-point instructions

- Added root `AGENTS.md` with the required pre-task reading, Git-rule, and post-task Memory-update instructions.
- Kept `AGENTS.md` intentionally short and delegated all detailed policy to the living documents under `docs/`.
- Verified the file references the three required documents and passed `git diff --check`.

### 2026-08-30 pull-request CI workflow

- Added `.github/workflows/ci.yml` for pull requests targeting `main` or `dev` only.
- Added the exact `backend` job on Ubuntu/Python 3.12: install `backend/requirements.txt`, Ruff, Black check, and pytest.
- Originally added the `frontend` job on Ubuntu/Node.js 20; this runtime mismatch was corrected to Node.js 22 in the follow-up verification below.
- Kept job identifiers and display names exactly `backend` and `frontend` for future required-check selection.
- Verified Ruff, Black, pytest, and pytest-asyncio are pinned in `backend/requirements.txt`; verified the frontend `lint` and `build` scripts exist.
- Parsed the workflow as YAML and asserted its only trigger, target branches, job keys/names, runners, working directories, runtime versions, and command order.
- Ran the pinned backend CI tools locally: Ruff and Black passed; pytest initially collected zero tests and returned exit code 5. This blocker is resolved in the follow-up verification below.
- The frontend lint and production-build commands passed in the installed environment; exact Node 22 execution was verified in the follow-up below.
- Branch-protection/ruleset changes remain a manual GitHub settings action after merge and were not touched.

### 2026-08-30 CI fixes and isolated environments

- Added empty `backend/tests/__init__.py` and a maintainable `/health` smoke test using FastAPI TestClient. The test verifies application bootstrap, HTTP 200, and the exact `status`/`service` JSON contract.
- Correctly selected `httpx2==2.12.0` for Starlette TestClient after following its upstream migration warning. The 2026-09-02 session mistakenly reclassified this as an incorrect dependency; that assessment and replacement were reversed on 2026-09-03.
- Updated the frontend CI runtime from Node.js 20 to Node.js 22 to match `frontend/package.json`.
- Created and activated separate ignored Python 3.12.13 environments at `backend/venv` and `ai/venv`; installed each requirements file and passed `pip check` in both.
- Confirmed `.gitignore` rules for both `.venv/` and `venv/` exclude each environment; neither appears in Git status.
- Fully installed and import-tested the AI/CV stack. The default PyTorch/TorchVision wheels are CPU-only on this machine, so CPU-only setup needs no special install command. GPU/CUDA setup remains hardware-specific and must use the official PyTorch selector.
- Parsed `.github/workflows/ci.yml` successfully and asserted the `main`/`dev` PR targets, exact `backend`/`frontend` jobs, and Node.js 22 configuration.
- Passed backend Ruff, `black --check .` (27 files unchanged), and pytest (`1 passed`, no warnings). Passed frontend `npm install`, lint, TypeScript checks, and the optimized production build under Node.js 22.23.2.
- `npm install` reported zero vulnerabilities; npm 11 also emitted an informational install-script review notice for `unrs-resolver`, which did not block lint or build.
- Passed `git diff --check`; Git emitted only existing Windows LF-to-CRLF conversion notices.
- Branch-protection/ruleset configuration remains the one manual action after merge: require exact `backend` and `frontend` checks on `main` and `dev`. No GitHub settings were changed.

## Session history

### 2026-08-04 — Earlier scaffold (superseded where inconsistent)

An earlier scaffold created the main folders and broad placeholder set. Its Memory entry also claimed Redis/Celery/MLflow, ResNet-50, Grad-CAM, extra defect categories, database models, WebSocket management, and authentication helpers. Those choices exceeded the stated foundation scope or were actual premature logic.

### 2026-08-29 — Foundation rebuilt and documented

The scaffold was brought back to the requested website-only, one-FastAPI-backend scope. Dependencies were modernized, conflicting/deprecated choices removed, feature files converted to purpose-only placeholders, environment/infrastructure files corrected, and the living documentation rewritten with explicit open decisions and honest implementation status.

### 2026-08-30 — Root agent instructions added

Added a concise `AGENTS.md` entry point that requires agents to read Memory, Rules, and Phases, follow the documented Git workflow, and update Memory after every completed task.

### 2026-08-30 — Pull-request CI added

Added the `backend` and `frontend` GitHub Actions jobs for pull requests into `main` and `dev`, documented current first-run blockers, and left protected-branch rulesets unchanged for manual configuration after merge.

### 2026-08-30 — CI blockers fixed and Python environments installed

Added the real health smoke test, aligned CI with Node.js 22, installed separate backend and AI Python 3.12 environments, verified the CPU-only AI build, and passed the complete local CI-equivalent validation. The HTTPX2 direct pin selected in this session was correct for Starlette 1.6.0. It was mistakenly replaced on 2026-09-02 and restored on 2026-09-03. No commit, push, protected branch, or ruleset change was made.

### 2026-09-02 — Mistaken HTTPX replacement (superseded 2026-09-03)

- Manual `pip show`, PyPI, and `pip index versions` checks were performed, but their interpretation was wrong. HTTPX2 being a separate distribution with an empty `Required-by` field did not mean it was unrelated or unused: optional dependencies can be consumed without appearing there.
- HTTPX 0.28.1 was verified as the stable HTTPX release at the time, but that did not establish the correct dependency for this project's Starlette version.
- Mistakenly replaced `httpx2==2.12.0` with `httpx==0.28.1`, uninstalled HTTPX2 and its `httpcore2`/`truststore` dependencies from `backend/venv`, and reinstalled requirements. These were actual actions, not a valid correction; they were reversed on 2026-09-03.
- Ruff, Black, pytest (`1 passed`), and `pip check` passed using Starlette's deprecated HTTPX fallback. The observed deprecation warning explicitly recommended HTTPX2 and should have prompted correction of the diagnosis.
- The direct-requirement import/metadata audit found no other mismatch, but failed to interpret the version-specific optional TestClient dependency correctly.
- `ai/venv` was independently checked: `pip check` and core AI/CV imports passed, with HTTPX 0.28.1 through its own dependency graph and no HTTPX2.
- Retracted diagnosis: there was no original missing TestClient pin masked by FastAPI-Mail. Manual verification did not uncover an HTTPX2 defect, and CI had no such defect to catch; the agent incorrectly inferred one from metadata. The later fallback still passing did not justify replacing the original correct pin.
- Added dependency-identity verification guidance to Rules; that useful general policy was expanded on 2026-09-03 to require checking the consuming library's exact version, optional dependencies, and actual runtime adapter.
- Remained on `features/zarwan`; no commit, push, protected branch, or branch-protection/ruleset change was made.

### 2026-09-03 — Correct HTTPX2 pin restored and record amended

- Rechecked the [official Starlette 1.6.0 PyPI dependency section](https://pypi.org/project/starlette/1.6.0/#dependencies), which identifies HTTPX2 for TestClient. Installed Starlette source first imports `httpx2 as httpx`; standard HTTPX is only its deprecated fallback.
- Restored `httpx2==2.12.0` in `backend/requirements.txt`. The original pin was correct all along for the project's currently resolved Starlette 1.6.0; the previous replacement was an agent verification error.
- Uninstalled HTTPX from `backend/venv`, then reinstalled requirements using that environment's Python 3.12.13 interpreter. The sandbox initially blocked PyPI access; the network-enabled retry installed HTTPX2 2.12.0, HTTPCore2 2.12.0, Truststore 0.10.4, and HTTPX 0.28.1 successfully. HTTPX was correctly reintroduced by FastAPI-Mail 1.6.8's independent `httpx>=0.28.1` requirement.
- Asserted at runtime that `starlette.testclient.httpx is httpx2`, with version 2.12.0 loaded from `backend/venv`. TestClient no longer uses the transitive HTTPX fallback.
- Passed `python -m ruff check .`, `python -m black --check .` (27 files unchanged), pytest (`tests/test_health.py`: `1 passed`, no warnings), and `python -m pip check` (no broken requirements). Local Black and pytest caches were redirected to writable temporary directories because of sandbox cache permissions; no warnings were suppressed.
- Corrected the current-state summary, decision table, cautions, and historical misdiagnosis in this file. Amended Rules to preserve package verification while requiring evidence from the consuming framework's specific version and runtime imports.
- No product code, tests, frontend, AI environment, or CI workflow was changed. Phase completion is unchanged; the existing manual GitHub required-check configuration remains outstanding.
- Remained on `features/zarwan`; no commit, push, protected branch, or branch-protection/ruleset change was made.

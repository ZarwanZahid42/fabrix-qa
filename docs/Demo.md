# Local end-to-end prototype

**Verified:** 2026-09-13. Detection → provisional grading → one-page results.
This is a loopback-only faculty demo, not a deployed inspection system.

## Run (Windows PowerShell)

Use two terminals, both initially at `C:\FabriX-QA FYP`. Existing separate
Python 3.12 environments must have their respective requirements installed;
`frontend/node_modules` must be installed. Node 22 is the repository/CI baseline;
this session's local lint/build used installed Node 24.18.0. No dependencies were
added. The trusted, supplied `ai/models/best.pt` must exist locally.

Terminal 1 (single backend worker; leave running):

```powershell
Set-Location 'C:\FabriX-QA FYP'
.\backend\venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Terminal 2:

```powershell
Set-Location 'C:\FabriX-QA FYP\frontend'
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Open `http://localhost:3000`. Use the top-header `Role: Operator | Manager` switch
to test RBAC locks, upload one fabric swatch or multiple roll frame images (using
`+ Add more` and the **Roll Batch Thumbnail Strip**), optionally register a clean
swatch via **Set as Golden Baseline** (as Manager) or select **Standard / Export Strict**,
press **Analyze sample →** or **Analyze Roll (N Images) →**, review
`Boxes` / `Heatmap` / `Preprocessed` / `Original` / `Zoom 1.5x` (shortcuts `1`/`2`/`3`/`Z`),
inspect honey-amber **Needs Review** pills and dismiss false positives per frame live,
check the combined **ASTM 4-POINT GRADE** density and `X% Clean Yield (clean/total Frames)`,
**SPATIAL DEFECT MAP** cross-frame track-alignment guide, and click **Export Certificate**
to download the official Roll Quality Certificate from `POST /report/certificate`.
Health: `http://localhost:8000/health`; interactive contract: `/docs` on that server.

Verified local examples:

- Image: `ai/datasets/processed/images/val/tilda_400_3bbae27482699754e661.jpg`.
  One stain, confidence ~0.91234, 2 provisional points, grade A.
- Video: `artifacts/inference_v2/real_validation_slideshow.avi`.
  28 frames / 7 seconds / 640×640 / 4 FPS; 26 observations, 52 points, grade D.
  This is a slideshow made from real validation images, **not factory footage**.
  Its repeated frames intentionally expose the lack of temporal deduplication.

If these ignored samples are unavailable on another checkout, use a real local
fabric image or short supported video. Do not expect identical scores on new data.

## Configuration and boundaries

- The browser reads `NEXT_PUBLIC_API_URL`, default `http://localhost:8000`.
  To override, copy `frontend/.env.example` to `frontend/.env.local`, edit it,
  and restart/rebuild Next.js. Root `.env` is not automatically loaded by Next.js.
- FastAPI reads `FABRIX_FRONTEND_ORIGINS` (comma-separated; defaults to localhost
  and 127.0.0.1 on port 3000). CORS is not authentication.
- AI runtime defaults to repository `ai/venv/Scripts/python.exe` on Windows
  (`ai/venv/bin/python` on Linux). Optional `FABRIX_AI_PYTHON` must be an absolute
  path to a trusted interpreter. Set backend overrides in the terminal environment;
  the provided start command does not automatically load root `.env`.
- Only the shared detector's defaults are used: `best.pt` (YOLOv8n Baseline v3,
  `SHA-256 113b67e74d79c849669061a791aedadfee6842b84f6659820680aa8460322453`; prior
  v2 retained locally as `best_v2.pt`), CPU, confidence 0.25,
  IoU 0.7, `agnostic_nms=True`, input 640. Legacy `.env.example` model/threshold placeholders do not
  configure this endpoint. Weights and dataset processing remain unchanged.
- Do not bind this unauthenticated demo publicly, run multiple backend workers,
  or treat the existing Docker scaffold as a verified integrated deployment.
  Compose has not been adapted to provision the separate AI environment.

## API contract

`POST /api/analyze`, multipart field **file**; no authentication in this demo.
The JSON response contains:

- `analysis_id`, `media_type`, `annotated_url` (relative backend URL).
- `detections`: `class_id`, `class_name`, `confidence` (0–1), `xyxy` (original
  pixel coordinates), `penalty_points`, nullable `frame_index`/`time_seconds`.
- `total_points`, `grade`, `defect_count`, `defect_breakdown_by_class`
  (each entry contains `count` and `points`).
- `policy: "demo-v1"`, `provisional: true`, `model_sha256`, `frames_processed`,
  `counting_basis`, `warnings`.

`GET /api/results/{analysis_id}/annotated.png` or `annotated.webm` serves only
completed annotated media. Uploads, checkpoint, logs and arbitrary paths are not
served. Output video is silent VP8/WebM (verified in the browser), preserving
frame dimensions/FPS. The shared CLI also retains AVI/MJPG and MP4/mp4v support.

Limits: 25 MiB per upload; PNG/JPEG images ≤16 MP; decodable MP4/AVI/MOV/WebM
videos ≤30 seconds, ≤300 frames, ≤1920×1080 pixel budget; ≤5,000 video observations.
Metadata is preflighted and frame/pixel caps are enforced while decoding.
One nonblocking process-local lock permits one analysis at a time (409 when busy).
The synchronous FastAPI handler runs in its threadpool; a child process uses the
AI environment, with a 120-second deadline. The browser aborts after 150 seconds.
There is no queue, database, additional HTTP service or Node.js API.

Expected errors: 413 oversized upload; 415 unsupported extension; 422 empty,
corrupt or out-of-limit media; 503 missing AI runtime/checkpoint; 504 timeout;
500 unexpected worker failure (inspect local `error.log`). Extension/content-type
alone is not trusted: the worker must decode the file. Upload parsing/spooling
occurs before the application limit; this is not production ingress hardening.

Artifacts are retained under ignored `artifacts/demo/{analysis_id}/`, including
failed inputs/diagnostics. There is no automatic retention/deletion policy or
result history UI. Review disk use and manually remove only identified demo
artifact directories when no longer needed. Do not use sensitive factory footage
until authentication, retention and deployment hardening are implemented.

## ASTM D5430-13 4-point grading & quality analytics (2026-12-02)

`backend/app/services/grading_engine.py` implements **ASTM D5430-13** physical size
scoring using configurable `pixels_per_inch` (default `25.4`) and
`fabric_width_inches` (default `60.0`):

- **Non-hole defects (`max(width_in, height_in)`):** `<=3.0 in` = 1 pt; `>3.0–6.0 in` = 2 pts; `>6.0–9.0 in` = 3 pts; `>9.0 in` = 4 pts.
- **Hole rule:** `<=1.0 in` = 2 pts; `>1.0 in` = 4 pts.
- **Max 4 points per frame / 36-inch linear yard:** caps any single frame's contribution at `4` points (`capped_penalty_points`).
- **100 sq. yds normalization:** `(capped_penalty_points * 3600) / (inspected_length_inches * fabric_width_inches)`.
- **Buyer strictness presets:** `standard` (A `0–20`, B `21–40`, C `>40`) and `export_strict` (A `0–12`, B `13–28`, C `>28`).
- **Additional backend endpoints:** `POST /analyze-roll` (`/api/analyze-roll`, accepting `1..24` uploaded `files` for multi-image roll aggregation with per-frame `preprocessed_image`, `heatmap_image`, `original_image`, `frame_grade`, `frame_points`, and `latency_ms`), `POST /recalculate-grade`, `GET/POST/PUT /grading/thresholds`, `GET/POST /baseline/golden` (OpenCV weave histogram + Laplacian variance + edge density), `POST /alerts/acknowledge`, and `POST /report/certificate` (also mounted under `/api/...`), with `X-User-Role` (`operator` default, `manager` required for privileged actions).

Physical camera-rig calibration, video object tracking/deduplication, CNN/autoencoder
fusion, JWT authentication, and PostgreSQL/MongoDB persistence remain future work.

## Verification

Backend (from `backend/`):

```powershell
.\venv\Scripts\python.exe -m ruff check .
$env:BLACK_NUM_WORKERS = '1'
$env:BLACK_CACHE_DIR = Join-Path (Resolve-Path ..).Path 'artifacts/black-cache'
.\venv\Scripts\python.exe -m black --check .
$demoTestBase = Join-Path (Resolve-Path ..).Path ('artifacts/pytest-demo-' + [guid]::NewGuid().ToString('N'))
$env:FABRIX_REAL_TESTS = '1'
.\venv\Scripts\python.exe -m pytest -q --basetemp $demoTestBase -p no:cacheprovider
.\venv\Scripts\python.exe -m pip check
```

`FABRIX_REAL_TESTS=1` runs actual checkpoint image/video integration and corrupt
image rejection. Without it, three integration tests are explicitly skipped
because CI does not contain the ignored AI environment, weights or dataset.
Regular tests still verify grading boundaries, malformed input, HTTP contracts,
upload limits, busy handling, CORS, output access and health. The unique workspace
temp directory avoids the local account's pytest temporary-directory permission
issue; this is not required on a healthy CI runner.

Frontend (from `frontend/`):

```powershell
npm run lint
npm run build
node --experimental-strip-types --test tests/analysis.test.mjs
```

The last command is an additional local response-parser test on the installed
Node runtime, not a newly added CI step; Node can emit a non-failing module-type
inference notice for the imported TypeScript file. Stop the dev server before switching
between production builds and interactive development if Next's generated files
become stale. Existing protected-branch CI job names and settings are unchanged.

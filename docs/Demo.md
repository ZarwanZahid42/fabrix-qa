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

Open `http://localhost:3000`. Select a file (previewing its thumbnail and dimensions),
press **Analyze sample**, wait for CPU inference across the 3-step checklist, then
inspect `Boxes`, `Heatmap` (spatial density overlay from active boxes), `Original`,
and `Zoom 1.5x` views, dismiss/undo false-positive defect pills to recalculate the
provisional `demo-v1` grade live, toggle **Approve Grade**, **Export Summary**, or
restore earlier checks from the **Recent Session Checks** strip (`1`, `2`, `3`, `Z`
shortcuts, plus top-right Light/Dark theme switch).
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
One process-local lock serializes requests with a bounded 15-second wait (`409`
`"Analysis already in progress; wait and try again"` when exceeded). The
synchronous FastAPI handler dispatches jobs over newline-delimited JSON
(`stdin`/`stdout`) to one lazy persistent warm worker in `ai/venv` (3 startup
attempts with short backoff, auto-restart on worker crash, 120-second per-job
timeout killing/restarting hung workers, clean shutdown on app exit). Note that
Windows `WinError 4551` (Application Control policy blocking native `.dll`/`.pyd`
loads) is an OS-level block; keeping a warm worker reduces cold-import exposure
without removing the OS policy itself. The browser aborts after 150 seconds.
There is no external queue, database, additional HTTP service or Node.js API.

Expected errors: 409 analysis already in progress (after 15s wait); 413 oversized
upload; 415 unsupported extension; 422 empty, corrupt or out-of-limit user media
(`InputValidationError`); 503 missing AI runtime/checkpoint or persistent AI
worker startup failure after 3 attempts (including possible `WinError 4551`,
with `request_id`); 504 per-job timeout; 500 internal error with `request_id`
logged server-side (inspect local `error.log`). Extension/content-type alone is
not trusted: the worker must decode the file. Upload parsing/spooling occurs
before the application limit; this is not production ingress hardening.

Artifacts are stored under ignored `artifacts/demo/{analysis_id}/`, including
failed inputs/diagnostics. On FastAPI startup, `{analysis_id}` folders older
than 24 hours are automatically pruned; there is still no result history UI or
production archival policy. Do not use sensitive factory footage until
authentication, retention and deployment hardening are implemented.

## Provisional scoring — not an international four-point score

The explicitly authorized placeholder policy is deterministic **demo-v1**:

| Detection class | Points per observation |
|---|---:|
| weave_error, crease | 1 |
| stain, foreign_object, pattern_break | 2 |
| aitex_unmapped, tilda_unmapped | 3 |
| hole, edge_damage | 4 |

Raw total bands: **A 0–4; B 5–9; C 10–19; D ≥20**. Confidence is certainty, not
severity; boxes are not converted into physical dimensions. The two unmapped
IDs remain untrained reserved buckets, not evidence-backed defect categories.
Video scores count every frame observation, including the same defect repeatedly.
Neither image nor video score is normalized by roll area. Zero observations gets
A/0 for the unit-testable demo, **not a certificate of defect-free fabric**.

Validated size-based four-point rules, buyer-approved grades, tracking/deduplication,
physical calibration, yield loss, CNN/autoencoder fusion, heatmaps, live capture,
JWT/RBAC, persistence, alerts and full dashboards remain unimplemented.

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

The last command runs six local contract, recalculation, spatial-map and export
unit tests on the installed Node runtime, not a newly added CI step; Node can emit a non-failing module-type
inference notice for the imported TypeScript file. Stop the dev server before switching
between production builds and interactive development if Next's generated files
become stale. Existing protected-branch CI job names and settings are unchanged.

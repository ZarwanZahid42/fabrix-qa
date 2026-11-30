# FabriX-QA — FYP1 Proposal-Based Technical Audit & Progress Report

**Audit Date:** 2026-11-30 (Updated against official FYP Proposal)  
**Proposal Audited:** `docs/FabriX-QA FYP Proposal Final.docx` (`264,930` bytes; dated `11 March 2026`; Supervisor: Dr. Abid Sohail Bhutta, COMSATS University Islamabad, Lahore Campus)  
**Branch Audited:** `features/zarwan` (HEAD `c5ca518`, uncommitted local-demo working tree preserved untouched)  
**Team:** Zarwan Zahid (`FA23-BCS-172`) & Malik Kaynat Tabussum (`FA23-BCS-081`)  
**Target Milestone:** FYP1 Mid-Evaluation (~30% completion benchmark)

| Scoring Method | Verified Score | Status vs. 30% Target |
|---|---:|---|
| **Method (a) — Proposal Sub-Features, Module-Weighted (`Partial = 0.5`)** | **22.46%** | **BELOW 30%** (`-7.54` percentage points) |
| **Method (b) — Simple Count (`Verified/Working` items / `38` total proposal items)** | **10.53%** (`4 / 38`) | **BELOW 30%** (`-19.47` percentage points; `8` more verified items needed for `12/38 = 31.58%`) |
| *(Reference: Unweighted Simple Ratio with `Partial = 0.5`)* | *23.68%* (`9.0 / 38`) | *BELOW 30%* (`-6.32` percentage points) |
| *(Previous Audit — Without Proposal, scored against `PRD.md` / `Phases.md`)* | *28.30%* | *BELOW 30%* (`-1.70` percentage points — see Section 10) |

---

## 1. Executive & project summary

**FabriX-QA** is a 12-month Research & Development final-year project proposing an edge-deployed, AI-powered fabric defect detection, pattern/anomaly analysis, ASTM D5430 4-point digital grading, industrial yield analytics, multi-channel alerting, and RBAC management portal for textile SMEs.

When re-audited directly against `docs/FabriX-QA FYP Proposal Final.docx`—the contract FYP evaluators will hold the team to—verified completion drops from **`28.30%`** (against internal `PRD.md`) to **`22.46%` (module-weighted)** and **`10.53%` (`4 / 38` strict verified items)**. Why? Because `PRD.md` had silently omitted or softened several explicit proposal commitments that sit at `0%` in code: **noise reduction**, **grayscale conversion**, **Golden Sample calibration & comparison**, **structural/weaving-density analysis**, **2D digital roll defect mapping**, **machine-failure prediction & historical benchmarking**, **Operator-to-Manager alert escalation**, and a quantitative **`≥85%` real-time detection accuracy target** (current YOLOv8n v2 validation `mAP@0.5` is **`73.97%`** on CPU).

What **does** exist and work is genuine and well-tested: a reproducible 5-dataset preprocessing pipeline (`96,885` raw → `156,761` leak-checked images), a trained 7-class YOLOv8n detector (`ai/models/best.pt`), bounded local image and file-video inference (`ai/inference/run_detection.py`, `edge/stream_handler.py`), a FastAPI upload/grading/results endpoint (`POST /api/analyze`), a responsive single-page Next.js inspection UI (`frontend/app/page.tsx`), **60 passing automated tests**, and thorough living documentation.

---

## 2. Complete extraction of the FYP Proposal (`docs/FabriX-QA FYP Proposal Final.docx`)

All XML text, 4 native Word XML tables, and 6 embedded media images (`word/media/image1.png`–`image6.jpg`) were extracted directly from `word/document.xml` without altering project dependencies:

1. **Metadata & Plagiarism Certificate (§0):** Session `2023–2027`, Traditional R&D project; SDGs: *Industry, Innovation, and Infrastructure* & *Decent Work and Economic Growth*; Specializations: *AI*, *Data Science & Analytics*, *Web Development*. Supervisor: Associate Prof. **Abid Sohail Bhutta** (`11 March 2026`, similarity index `4%`; `image1.png`–`image3.png` are Turnitin/plagiarism screenshots; `image6.jpg` is the CUI logo).
2. **Abstract, Introduction, Problem Statement & Proposed Solution (§1–§3):** Identifies 6 SME textile pain points (*Manual Inspection Errors*, *Pattern Inconsistency*, *Notification Lag on Grade C waste*, *No Centralized Machine/Shift Analytics*, *Delayed Roll Verification*, *Environmental/Economic Waste*) and proposes the 7-module edge-to-dashboard architecture.
3. **Literature Review — Proposal Table 1 (§4, XML Table 2):**
   - **Uster Q-Bar:** Expensive, hardware-locked, no predictive analytics → *FabriX-QA:* low-cost PC deployment for SMEs using optimized YOLO models.
   - **Cognex In-Sight ViDi:** General-purpose AI requiring manual calibration, no textile grading reports → *FabriX-QA:* built-in Digital Grading Engine with automated international 4-Point reports.
   - **LoomData:** Text-only DB entries, no live CV, no edge stream analytics, no smart alerts → *FabriX-QA:* live camera quality monitoring + instant Smart Alerting Engine.
   - **Eastex:** No AI/CV layer, manual human entry → *FabriX-QA:* real-time pattern/anomaly detection + rule-based triggers.
   *(Note: XML Table 1 is the cover Project Details table; XML Table 2 is captioned "Table 1"; there is no table captioned "Table 2" in the `.docx`; XML Table 3 is captioned "Table 3: Project Stakeholders and roles".)*
4. **Benefits & Project Scope (§5–§6):** Promises benefits for *Manufacturers*, *Plant Managers*, *Maintenance Teams*, and *Clients* (digital verifiable 4-point roll certificate). Scope commits to a **12-month timeline** and 6 key functionalities: **Real-time camera-rate detection at `≥85%` accuracy**, **CNN pattern/anomaly logic**, **Automated 4-point scoring + defect heatmaps**, **Telecom/email alerts**, **Centralized fabric & machine health portal**, and **Local-node edge simulation**.
5. **The 7 Proposal Modules (§7):** Audited item-by-item in Section 3 below.
6. **System Limitations / Constraints (§8):** Lighting dependency; conveyor speed limits; **simulated hardware integration** (camera/video feeds only, no physical loom actuation); dataset fabric specificity; internet required for SMS/email/remote access; **mandatory initial Golden Sample calibration**.
7. **Tools & Technologies (§9):**
   - *Core/AI:* Python, JavaScript, TensorFlow / PyTorch, OpenCV, YOLOv8 / YOLOv11, Scikit-learn.
   - *Web:* React.js / Next.js, Node.js / FastAPI, WebSockets (`Socket.io`), Tailwind CSS / Bootstrap.
   - *Data:* PostgreSQL / MySQL, MongoDB, Redis.
   - *DevOps/Alerts:* Docker, AWS / Azure, Twilio (SMS) / Nodemailer (Email).
8. **Methodology, Data Gathering & Core Concepts (§10–§12):** Agile Scrum across **5 phases** (*Requirements & Design*, *AI & Vision Development*, *Edge & Logic Integration*, *Fullstack & Dashboard*, *Testing & Optimization*). Data gathering lists Kaggle/TILDA datasets, **industry visits & interviews**, **web scraping for Golden Samples**, **4-point standard manuals**, and GitHub/TF Hub research. Core Concepts: (1) *CNNs*, (2) *Anomaly Detection from perfect fabric examples*, (3) *Connected-PC Edge Computing (explicitly NOT sending video to cloud)*, (4) *International 4-Point A/B/C Grading*.
9. **Individual Task Split — Proposal Table 4 (§14, XML Table 4):**
   - **Zarwan Zahid (`FA23-BCS-172`):** ROI selection, heatmap generation & confidence scoring optimization (*M1 & M3*); Pattern & Anomaly Detector (*M2*); Industrial Data Science & Yield Analytics (*M5*); Backend rule-based escalation triggers, API routing & DB design (*M6 & M7*); Multi-container Docker deployment & Git branching workflows (*DevOps*).
   - **Malik Kaynat Tabussum (`FA23-BCS-081`):** Low-latency frame ingestion & multi-class defect classification (*M1 & M3*); Pattern & Anomaly Detector (*M2*); Automated ABC roll categorization & structural defect mapping logs + core digital grading engine (*M4*); Multi-channel notification delivery, React management dashboard UI & RBAC security (*M6 & M7*).
10. **Gantt Chart — Proposal Table 5 (§15, Embedded PNG Images `word/media/image4.png` & `image5.png`):**
    > **Extraction Note:** Table 5 is **not** a Word XML table; it is embedded as two raster PNG images (`image4.png` chart + `image5.png` phase legend). Both images were extracted and visually read directly at full resolution:
    - **Phase 1 — Initiation & Req Engineering:** Requirements Gathering (`M1–M3`), Literature Review (`M1–M4`), System Architecture Design (`M2–M4`).
    - **Phase 2 — Data Eng & Preprocessing:** Dataset Collection (`M2–M5`), Dataset Cleaning & Annotation (`M3–M6`), CV Preprocessing (`M4–M7`).
    - **Phase 3 — AI Core Model Development:** YOLO/CNN Model Development (`M4–M9`), Hyperparameter Tuning & Retraining (`M6–M9`), Pattern & Anomaly Detection (`M6–M10`).
    - **Phase 4 — Core Logic & Backend Arch:** Digital Grading Engine (`M7–M10`), Database Design & Dev (`M7–M10`), Backend API Dev (`M8–M11`).
    - **Phase 5 — Frontend UI & Analytics:** Dashboard UI/UX (`M8–M11`), Analytics & Yield (`M9–M12`), Notification System (`M9–M11`).
    - **Phase 6 — System Integration & Hardening:** AI + Backend Integration (`M10–M12`), Full System Integration (`M9–M12`), Testing & Validation (`M9–M12`).
    - **Phase 7 — DevOps Deployment & Closure:** Docker Deployment (`M10–M12`), Documentation & Report Writing (`M8–M12`), Final Presentation (`M11–M12`).
11. **References (§17):** YOLOv3 (Redmon & Farhadi 2018), **ASTM D5430-13** (*Standard Test Methods for Visually Inspecting and Grading Fabrics*), MVTec AD (Bergmann et al. 2019), OpenCV 4.8 docs, TensorFlow/PyTorch docs, React Context API docs, Twilio docs, Node.js docs, VGG Image Annotator (VIA), Kaggle Datasets.

---

## 3. Proposal sub-feature checklist (verified against actual code)

Scoring key for Step 4: **`Verified` / `Working` = `1.0`**, **`Partial` = `0.5`**, **`Not started` = `0.0`**. Every row was checked against source files, imports, and executed test suites—never assumed from Markdown docs.

### Module 1: Edge Stream Handler & Pre-Processor (Weight: `10%`)

| ID | Proposal Sub-Feature | Status | Credit | Code-Level Evidence & Gap |
|---|---|---|---:|---|
| **M1.1** | **Frame Ingestion** (high-quality camera/video capture at camera FPS) | **Partial** | `0.5` | `edge/stream_handler.py` (155 lines) decodes recorded MP4/AVI/WebM files frame-by-frame with bounded memory and post-encode decode verification (`test_video_all_frames_timing_and_no_overwrite` PASS). **Missing:** live USB/RTSP/IP camera capture, reconnect, and real-time camera-FPS streaming. |
| **M1.2** | **Pre-processing: Noise Reduction** | **Not started** | `0.0` | Code scan confirms **zero** denoising (`GaussianBlur`, `medianBlur`, `fastNlMeans`) on input frames in `edge/` or `ai/` (`GaussianBlur` appears only in `synthetic_defects.py` to draw artificial crease shadows). |
| **M1.3** | **Pre-processing: Grayscale Conversion** | **Not started** | `0.0` | Code scan confirms **zero** grayscale input conversion; `FabricDetector.predict()` (`ai/inference/run_detection.py:77`) strictly requires 3-channel BGR (`HxWx3`), and `.convert("L")` in `build_dataset.py:86` reads binary annotation masks only. |
| **M1.4** | **Region of Interest (ROI) Selection** (crop to fabric boundaries) | **Not started** | `0.0` | `edge/roi_selector.py` (1 line) and `ai/preprocessing/patch_extractor.py` (1 line) are comment-only placeholders. (Offline AITEX 256×256 tiling exists in `build_dataset.py`, not live/upload ROI selection.) |

### Module 2: Pattern & Anomaly Detector (Weight: `12%`)

| ID | Proposal Sub-Feature | Status | Credit | Code-Level Evidence & Gap |
|---|---|---|---:|---|
| **M2.1** | **Golden Sample Comparison & Initial Calibration** (§7 M2, §8, §11) | **Not started** | `0.0` | Zero reference/golden-sample upload, storage, calibration, or template/feature comparison exists anywhere in `ai/`, `edge/`, `backend/`, or `frontend/`. |
| **M2.2** | **Structural / Weaving-Density Analysis** (§7 M2, §9 OpenCV texture) | **Not started** | `0.0` | Zero FFT, Gabor, GLCM, or thread/weave-density structural analysis exists in the repository. |
| **M2.3** | **Pattern Break Detection** | **Partial** | `0.5` | YOLOv8n `ai/models/best.pt` includes class `6: pattern_break` (`AP50 = 0.7136` on 15 val images in `validation_metrics.json`), trained on MVTec AD `carpet`/`grid`. **Missing:** MVTec `carpet`/`grid` (cuts, glue, metal) is a coarse texture proxy, not true printed-fabric repeat-pattern mismatch. |
| **M2.4** | **Unsupervised Reconstruction / Anomaly Drift Model** (§3, §9, §10, §12) | **Not started** | `0.0` | `ai/training/train_autoencoder.py` and `ai/inference/defect_detector.py` are 1-line placeholders, and `scikit-learn` (`ai/requirements.txt`) has `0` imports in code. (ZJU `normal_train.txt` data prep is credited under `TD.1`.) |

### Module 3: Deep Learning Defect Classifier (Weight: `18%`)

| ID | Proposal Sub-Feature | Status | Credit | Code-Level Evidence & Gap |
|---|---|---|---:|---|
| **M3.1** | **Multi-Class Defect Classification** (holes, oil stains, pattern mismatch, print/weave errors) | **Partial** | `0.5` | YOLOv8n `best.pt` + `run_detection.py` classify 7 active classes (`hole`, `weave_error`, `stain`, `foreign_object`, `crease`, `edge_damage`, `pattern_break`) on real images/videos (`24/24` real-pipeline backend tests PASS). **Missing:** standalone CNN (`train_classifier.py` = 1 line), no `print_error` class, and `edge_damage` has only 2 val tiles (`AP50 = 0.495`, missed at `conf=0.25`). |
| **M3.2** | **Spatial Localization: Bounding Boxes** | **Verified** | `1.0` | `FabricDetector.predict()` & `annotate()` (`ai/inference/run_detection.py`) output validated original-pixel `xyxy` boxes and OpenCV overlays; verified by `test_detection.py` (`5/5` PASS) and live `/api/analyze` (`[3.41, 215.84, 70.10, 285.08]` on TILDA stain). |
| **M3.3** | **Spatial Localization: Defect Heatmaps** (§6, §7 M3, §7 M7, Table 4) | **Not started** | `0.0` | `ai/inference/heatmap_generator.py` is a 1-line comment placeholder; zero Grad-CAM/activation/anomaly heatmaps exist in backend or UI. |
| **M3.4** | **Confidence Scoring** (probability score per defect to filter false positives) | **Verified** | `1.0` | `run_detection.py` emits finite `confidence ∈ [0, 1]` with `--conf` filtering (`0.25` default); validated in `backend/app/schemas/analysis.py`, tested in `test_detection.py` & `test_grading_engine.py`, and displayed as a percentage bar in `frontend/app/page.tsx`. *(Threshold F1 optimization remains future tuning.)* |
| **M3.5** | **Real-Time Camera-FPS Detection at `≥85%` Accuracy Target** (§6) | **Not started** *(Unmet)* | `0.0` | Measured validation `mAP@0.5 = 73.97%` (`< 85%`), macro recall `74.53%`, macro precision `71.72%`; local CPU inference runs ~`0.2–2` FPS (not real-time camera rate), and the `test` split is unevaluated (see Section 6). |

### Module 4: Digital Grading & 4-Point Engine (Weight: `12%`)

| ID | Proposal Sub-Feature | Status | Credit | Code-Level Evidence & Gap |
|---|---|---|---:|---|
| **M4.1** | **Point Calculation (1–4 pts by defect size & severity)** | **Partial** | `0.5` | `backend/app/services/grading_engine.py` assigns deterministic `1–4` severity proxy points by class name (`17/17` tests in `test_grading_engine.py` PASS). **Missing:** physical defect length/area sizing (inches/mm) per ASTM D5430-13 and video frame deduplication. |
| **M4.2** | **Per-50–100 Square Yard Area Normalization** (§7 M4, ASTM D5430-13) | **Not started** | `0.0` | Zero roll length, fabric width, pixel-to-inch calibration, or `points / 50–100 sq yd` normalization math exists in `grading_engine.py` or `api/grading.py` (1 line). |
| **M4.3** | **Automated Roll Categorization (Grade A, B, C)** | **Partial** | `0.5` | `grade_roll()` automatically assigns letter grades with tested exact boundaries (`test_exact_grade_boundaries`). **Missing:** outputs `A/B/C/D` on raw single-file sums rather than proposal's `A/B/C` roll bands, and repeated video frames inflate grades to `D`. |
| **M4.4** | **Digital Roll Defect Mapping** (spatial roll defect map & logs — §7 M4, Table 4) | **Not started** | `0.0` | Zero 2D roll-length × width digital defect map or structural defect mapping log exists in backend or frontend. |

### Module 5: Industrial Data Science & Yield Analytics (Weight: `8%`)

| ID | Proposal Sub-Feature | Status | Credit | Code-Level Evidence & Gap |
|---|---|---|---:|---|
| **M5.1** | **Yield Percentage Calculation** (good vs. wasted fabric & financial loss) | **Not started** | `0.0` | `backend/app/services/report_service.py` (1 line) and `api/reports.py` (1 line) are placeholders; zero yield % or waste math exists. |
| **M5.2** | **Machine Failure Trends** (defect pattern analysis to predict machine faults) | **Not started** | `0.0` | Zero machine ID schema, defect-pattern recurrence detector, or Scikit-learn fault trend logic exists. |
| **M5.3** | **Historical Performance Benchmarking** (current vs. past month/year) | **Not started** | `0.0` | Zero historical persistence or period-over-period benchmarking logic exists. |

### Module 6: Smart Alerting & Notification Engine (Weight: `8%`)

| ID | Proposal Sub-Feature | Status | Credit | Code-Level Evidence & Gap |
|---|---|---|---:|---|
| **M6.1** | **Rule-Based Triggers** (Grade C / high defect-frequency rules) | **Not started** | `0.0` | `backend/app/services/notification_service.py`, `api/alerts.py`, and `schemas/alert.py` are 1-line placeholders. |
| **M6.2** | **Multi-Channel Delivery: WebSockets** (live dashboard push) | **Not started** | `0.0` | `backend/app/websockets/defect_stream.py` and `frontend/lib/websocket.ts` are 1-line placeholders. |
| **M6.3** | **Multi-Channel Delivery: SMS (Twilio)** | **Not started** | `0.0` | `twilio==9.11.0` is pinned in `backend/requirements.txt`, but `0` lines of Twilio integration exist. |
| **M6.4** | **Multi-Channel Delivery: Email** (defect report emails) | **Not started** | `0.0` | `fastapi-mail==1.6.8` is pinned in `backend/requirements.txt`, but `0` lines of SMTP email integration exist. |
| **M6.5** | **Escalation Logic** (minor → Operator only; major → Manager) | **Not started** | `0.0` | Zero severity-to-role routing, cooldown, or escalation logic exists. |

### Module 7: Management Dashboard & Reporting Portal (Weight: `12%`)

| ID | Proposal Sub-Feature | Status | Credit | Code-Level Evidence & Gap |
|---|---|---|---:|---|
| **M7.1** | **Live Quality Monitoring UI** (marked boxes/heatmaps, start/stop inspection) | **Partial** | `0.5` | `frontend/app/page.tsx` (100 lines) + `lib/analysis.ts` (63 lines) upload & display real annotated PNG/VP8-WebM media, grade, class chips, and paginated detection table (`npm run lint`, `npm run build`, `analysis.test.mjs` 2/2, live HTTP PASS). **Missing:** live camera WebSocket feed, heatmaps, live roll map, and Operator start/stop stream controls. |
| **M7.2** | **Automated Report Generation & Saved Roll/Machine History** | **Not started** | `0.0` | `frontend/app/(dashboard)/reports/page.tsx` (6 lines) and `backend/app/services/report_service.py` (1 line) are stubs; no saved roll/machine/client reports or exports exist. |
| **M7.3** | **Role-Specific Portal Views** (`Operator`, `Maintenance`, `Manager` UIs & charts) | **Not started** | `0.0` | `(dashboard)/layout.tsx`, `/overview`, `/alerts`, `/reports`, `/settings` are 5–6 line unlinked stubs; `frontend/components/**` contains only `.gitkeep` (`recharts` unused). |

### Cross-Cutting Bucket A: Auth/RBAC + Database (Weight: `10%`)

| ID | Proposal Deliverable | Status | Credit | Code-Level Evidence & Gap |
|---|---|---|---:|---|
| **AD.1** | **User Authentication & RBAC Security** (`Operator`, `Maintenance`, `Manager` — §3, §7 M7, Table 4) | **Not started** | `0.0` | `core/security.py`, `api/auth.py`, `models/user.py`, `schemas/user.py`, `frontend/lib/auth.ts`, and `auth/login/page.tsx` are 1–6 line placeholders (`PyJWT` & `pwdlib` unused). |
| **AD.2** | **PostgreSQL Relational Database** (grading & machine logs — §9, Table 4) | **Not started** | `0.0` | `core/database.py`, `models/{defect_record,grade_record}.py`, and `docker/postgres/init.sql` are 1-line comments; Alembic is not initialized (`SQLAlchemy`/`asyncpg` unused). |
| **AD.3** | **MongoDB NoSQL Media & Map Storage** (defect images & maps — §9) | **Not started** | `0.0` | `docker/mongo/init.js` is 1 line and `pymongo` is unused in backend code; demo writes unindexed local files under `artifacts/demo/`. |

### Cross-Cutting Bucket B: Testing, Deployment, AI/Data Ops & Docs (Weight: `10%`)

| ID | Proposal Deliverable | Status | Credit | Code-Level Evidence & Gap |
|---|---|---|---:|---|
| **TD.1** | **Multi-Dataset Collection, Cleaning, Repair & Preprocessing** (§10, §11, Gantt Phase 2) | **Verified** | `1.0` | `build_dataset.py` (1,440 lines), `synthetic_defects.py` (719 lines), `refresh_synthetic_edge.py`, `audit_yolo_labels.py`; `96,885` raw → `156,761` verified outputs (`210` val images confirmed on disk); `23/23` unit tests PASS. |
| **TD.2** | **YOLOv8 Model Training & Validation Pipeline** (§9, §10, Gantt Phase 3) | **Partial** | `0.5` | `colab_train_yolo.ipynb` (`6/6` tests PASS) + supplied `ai/models/best.pt` (`6.25 MB`, SHA-256 verified) + `validation_metrics.json` (`mAP50 = 0.7397`). **Missing:** Colab `run_metadata.json` lineage, v1 `inf`-loss resolution, hyperparameter sweep, and held-out `test` evaluation. |
| **TD.3** | **Simulated Local Edge Deployment** (§6 `Edge Simulation`, §8, §12 Concept 3) | **Partial** | `0.5` | Local CPU `FabricDetector` + `analyze_upload.py` worker runs end-to-end on local PC without cloud dependency (`5/5` inference tests + live HTTP PASS). **Missing:** model optimization (ONNX/quantization) and continuous simulated camera feed. |
| **TD.4** | **Multi-Container Docker Deployment** (§9, Table 4, Gantt Phase 7) | **Partial** | `0.5` | `backend/Dockerfile` + `docker/docker-compose.yml` (`postgres`, `mongo`, `backend`, `frontend`) pass `docker compose config`. **Missing:** Docker daemon runtime unverified here; `Dockerfile`/Compose do not provision `ai/venv` or mount `best.pt` (container `/api/analyze` returns `503`); no prod frontend `Dockerfile`. |
| **TD.5** | **Cloud Hosting (`AWS / Azure`)** (§9) | **Not started** | `0.0` | Zero AWS/Azure deployment configs or IaC exist (also contradicts Proposal §12 edge-only statement; see Section 4). |
| **TD.6** | **Git Branching Workflow, CI & Automated Testing** (§10, Table 4) | **Partial** | `0.5` | `.github/workflows/ci.yml` + `60` passing local tests (`24` backend `pytest`, `34` AI `unittest`, `2` frontend Node tests) + `ruff`/`black`/`eslint`/`next build` PASS. **Missing:** demo work (`25` paths) is uncommitted on `features/zarwan`; `features/kaynat` has `0` separate commits; AI tests not in GitHub CI; branch rulesets manual. |
| **TD.7** | **Living Engineering Documentation & Specifications** (Gantt Phase 7, `docs/`) | **Working** | `1.0` | `AGENTS.md`, `README.md`, `docs/{PRD,Architecture,Rules,Phases,Design,Memory,Demo}.md`, `ai/datasets/README.md`, `ai/models/README.md`, plus `FabriX-QA FYP Proposal Final.docx` now present in `docs/`. |

---

## 4. Proposal vs. project documents (`PRD.md` / `Architecture.md` / `Memory.md`)

Every discrepancy or silent omission between `FabriX-QA FYP Proposal Final.docx` and the repository's living documentation is cataloged below:

| # | Topic | What the Proposal Says | What `PRD` / `Architecture` / `Memory` / Code Have | Classification: Justified Deviation vs. Owed Gap |
|---:|---|---|---|---|
| **1** | **Backend Runtime** | `Node.js / FastAPI` (§9) + Node.js reference (§17) | Single **FastAPI** Python backend; explicitly bans a second Node.js backend (`Memory.md`). | **Justified deviation — document.** Proposal listed slash-alternatives; choosing FastAPI-only avoids dual-backend overhead for a 2-person team. |
| **2** | **WebSocket Library** | `WebSockets (Socket.io)` (§9) | Native FastAPI/browser WebSockets (`Rules.md`); **code has neither** (`defect_stream.py` = 1 line). | **Library swap justified; feature is an OWED GAP.** Native `ws://` fits FastAPI, but live WebSocket streaming (`M6.2`, `M7.1`) must still be built. |
| **3** | **Stream Cache** | `Redis (Real-time data stream handling)` (§9) | Explicitly dropped from foundation (`Memory.md`); code allows only 1 sync upload via `threading.Lock` (`409` if busy). | **Justified simplification for file demo; stream buffering still OWED** when live camera ingestion is built (bounded asyncio ring buffer or Redis). |
| **4** | **Email Library & Alerts** | `Twilio (SMS) / Nodemailer (Email)` (§9) | `twilio` + Python `fastapi-mail` pinned; **code has neither** (`notification_service.py` = 1 line). | **`FastAPI-Mail` swap justified; SMS + Email delivery is a MAJOR OWED GAP** (`M6.3`, `M6.4`). |
| **5** | **Cloud vs. Edge Hosting** | §9 lists `Cloud Hosting: AWS / Azure`, contradicting §12 (*"performed on a connected PC... We will not be sending it to the cloud"*). | Local PC / single-VM Docker target (`PRD.md`, `Architecture.md`); zero cloud configs. | **Justified resolution of internal proposal contradiction — document** that edge inference stays local per §12. |
| **6** | **Noise Reduction & Grayscale** | Module 1 (§7) specifies **noise reduction** and **grayscale conversion** before AI inference. | **Silently dropped** in `PRD.md`; code requires **3-channel BGR** (`HxWx3`) with 640×640 letterboxing (`run_detection.py`). | **RGB is a justified technical deviation (must document!),** because oil stains/color contamination require color channels and YOLOv8 expects 3-channel RGB. |
| **7** | **Golden Sample Calibration** | Repeated in §7 M2, §8 Limitations, §11 Web Scraping, and §12 Concept 2 (*mandatory golden sample baseline*). | **Silently dropped** in `PRD.md` and `Architecture.md`; replaced by an unbuilt generic autoencoder; `0%` in code. | **CRITICAL OWED GAP.** Evaluators reading §7/§8 will ask where the Golden Sample is uploaded—must either implement reference-patch comparison or formally amend with supervisor. |
| **8** | **Weave-Density / Structural Analysis** | Module 2 (§7) specifies analyzing **inconsistencies in weaving densities**; §9 names OpenCV texture analysis & Scikit-learn. | **Silently dropped** in `PRD.md` and `Architecture.md`; `0%` in code (`scikit-learn` never imported). | **OWED GAP.** Must add FFT/GLCM weave-density check or formally rescope Module 2 with supervisor sign-off. |
| **9** | **Defect Class Names** | Names `oil stains, holes, pattern mismatch, and print errors` (§3, §7 M3). | `PRD.md` has `hole, stain, weave_error, pattern_break`; `best.pt` adds `foreign_object, crease, edge_damage` + 2 empty IDs, with **no `print_error` class**. | **Taxonomy deviation to document / partial gap.** `pattern_break` uses MVTec carpet/grid as proxy rather than true printed-textile errors. |
| **10** | **Spatial Heatmaps** | Promised in §6, §7 M3, §7 M7, and Table 4 (Zarwan). | Kept in `PRD.md` (`FR-006`), but `heatmap_generator.py` is a **1-line placeholder** (`0%` built). | **MAJOR OWED GAP** (`M3.3`, `M7.1`). |
| **11** | **Roll Grade Scale (`A/B/C` vs `A/B/C/D`)** | Consistently specifies **3 grades: `Grade A, B, and C`**, with `Grade C` triggering urgent alerts (§3, §7 M4, §7 M6, §12, §14, §16). | `PRD.md`, `Design.md`, and `grading_engine.py` use **4 grades: `A, B, C, D`** (`D ≥ 20` pts). | **Direct spec conflict — OWED FIX / ALIGNMENT.** Demo showing `Grade D` contradicts proposal's `A/B/C` scale and `Grade C` alert rule. |
| **12** | **4-Point Standard & Area Basis** | Cites **`ASTM D5430-13`** (§17 Ref 2), size+severity 1–4 pts, normalized **`per 50–100 square yards`** (§7 M4). | `Memory.md` treated standard citation as undecided; `PRD.md` wrote `per 100 sq yd`; `grading_engine.py` uses **unnormalized class-only points**. | **MAJOR OWED GAP** (`M4.1`, `M4.2`). Adopt the proposal's own `ASTM D5430-13` reference and implement physical size + area normalization. |
| **13** | **Digital Roll Defect Map** | Promised in §3, §7 M4, §7 M7, §9 MongoDB, and Table 4 (Kaynat: *structural defect mapping logs*). | **Silently dropped** from `PRD.md` functional requirements (`FR-001`–`FR-017`); `0%` in code. | **OWED GAP** (`M4.4`). High-visibility visual deliverable explicitly assigned to Kaynat in Table 4. |
| **14** | **Machine Failure Prediction & Historical Benchmarking** | Module 5 (§3, §5, §7 M5, §10, §16) promises **predicting machine/part failure** from defect patterns + **month/year benchmarking**. | `PRD.md` softened to descriptive maintenance trends and yield-loss formula; `0%` in code (`report_service.py` = 1 line). | **OWED GAP (`M5.1`–`M5.3`) + over-claim risk.** Build defect-recurrence/machine correlation & historical benchmarks; reframe "part failure prediction" honestly as statistical fault-pattern flagging. |
| **15** | **Alert Escalation & Operator Start/Stop** | Module 6 (§7) defines **Operator → Manager escalation**; Module 7 gives Operators **start/stop inspection** controls. | Escalation left open in `PRD.md` §10; Operator start/stop omitted in `PRD.md` role table; `0%` in code. | **OWED GAP** (`M6.5`, `M7.1`, `M7.3`). |
| **16** | **`≥85%` Real-Time Accuracy Target** | §6 commits to **camera-FPS processing at `≥85%` accuracy**. | `PRD.md` §6 deferred numerical targets; current `best.pt` has **`73.97%` val `mAP@0.5`** on CPU (~0.2–2 FPS). | **UNMET QUANTITATIVE TARGET + metric-definition mismatch** (see Section 6). |
| **17** | **Industry Visits, Interviews & Web Scraping** | §11 claims past-tense **textile industry visits/interviews**, **web scraping for Golden Samples**, and **VIA manual labeling** (§17). | `Phases.md` marks stakeholder interviews `[ ]` undone; data comes solely from 5 public datasets + OpenCV procedural synthetics (`synthetic_defects.py`). | **UNSUPPORTED PROPOSAL CLAIM — handle carefully.** Archive actual interview notes if visits occurred; otherwise disclose public + synthetic dataset provenance honestly. |
| **18** | **Team Task Split (Table 4 vs. Git)** | Table 4 splits M1–M4 & M6–M7 across both Zarwan and Kaynat (assigning Kaynat frame ingestion, multi-class classifier, M2, core M4 grading & defect maps, M6/M7 UI & RBAC). | All repository commits (`8dfa8f4`–`c5ca518`) and uncommitted demo files sit on `features/zarwan`; `features/kaynat` has `0` unique commits. | **CRITICAL VIVA / EVALUATION RISK.** Both members must commit and defend features aligned with Table 4 before evaluation. |
| **19** | **Phase Count & Schedule** | §10 defines **5 phases**, whereas Table 5 Gantt images (`image4.png`/`image5.png`) define **7 phases** placing Grading, DB, API, UI, Analytics, Alerts, and Docker in **Months 7–12**. | `Phases.md` uses the 5-phase text structure (`29/106` items checked). | **Documentation discrepancy — helpful context.** By the proposal's own Gantt chart, Month 6 only required Phases 1–2 + early YOLO/CNN work. |

---

## 5. Re-scoring against the proposal (both methods + exact arithmetic)

### 5.1 Method (a) — Weighted by module (`Verified/Working = 1.0`, `Partial = 0.5`, `Not started = 0.0`)

| Bucket | Weight | Sub-Feature Credits | Module Fraction | Arithmetic (`Weight × Fraction`) | Weighted Score |
|---|---:|---|---:|---|---:|
| **Module 1:** Edge Stream Handler & Pre-Processor | `10%` | `0.5 + 0 + 0 + 0` (`4` items) | `0.5 / 4 = 12.50%` | `10% × 0.1250` | **1.25%** |
| **Module 2:** Pattern & Anomaly Detector | `12%` | `0 + 0 + 0.5 + 0` (`4` items) | `0.5 / 4 = 12.50%` | `12% × 0.1250` | **1.50%** |
| **Module 3:** Deep Learning Defect Classifier | `18%` | `0.5 + 1.0 + 0 + 1.0 + 0` (`5` items) | `2.5 / 5 = 50.00%` | `18% × 0.5000` | **9.00%** |
| **Module 4:** Digital Grading & 4-Point Engine | `12%` | `0.5 + 0 + 0.5 + 0` (`4` items) | `1.0 / 4 = 25.00%` | `12% × 0.2500` | **3.00%** |
| **Module 5:** Industrial Data Science & Yield Analytics | `8%` | `0 + 0 + 0` (`3` items) | `0.0 / 3 = 0.00%` | `8% × 0.0000` | **0.00%** |
| **Module 6:** Smart Alerting & Notification Engine | `8%` | `0 + 0 + 0 + 0 + 0` (`5` items) | `0.0 / 5 = 0.00%` | `8% × 0.0000` | **0.00%** |
| **Module 7:** Management Dashboard & Reporting Portal | `12%` | `0.5 + 0 + 0` (`3` items) | `0.5 / 3 = 16.67%` | `12% × (0.5 / 3)` | **2.00%** |
| **Auth/RBAC + Database** | `10%` | `0 + 0 + 0` (`3` items) | `0.0 / 3 = 0.00%` | `10% × 0.0000` | **0.00%** |
| **Testing / Deployment / Docs** | `10%` | `1.0 + 0.5 + 0.5 + 0.5 + 0 + 0.5 + 1.0` (`7` items) | `4.0 / 7 = 57.14%` | `10% × (4.0 / 7)` | **5.71%** |
| **TOTAL — Method (a)** | **100%** | `4` Verified/Working, `10` Partial, `24` Not started (`38` total) | — | `16.75% + 5.7143%` | **22.46%** |

```text
Method (a) Weighted Score = 1.25 + 1.50 + 9.00 + 3.00 + 0.00 + 0.00 + 2.00 + 0.00 + (40 / 7)
                          = 16.75 + 5.7143...
                          = 22.46%
```

*(AI / Data Foundation share under Method (a): Modules 1–3 contribute `1.25% + 1.50% + 9.00% = 11.75%`, plus `TD.1–TD.3` `2.86%` = **`14.61%` out of `22.46%`**, meaning **`65.0%` of all proposal-credited progress** comes from AI/data/inference work.)*

### 5.2 Method (b) — Simple item count (`verified items / total proposal items`)

Across all **`38` proposal items** in Section 3:
- **`Verified` / `Working` (`1.0`):** **`4` items** (`M3.2` Bounding-box spatial localization, `M3.4` Confidence scoring, `TD.1` Multi-source dataset & preprocessing pipeline, `TD.7` Living technical documentation).
- **`Partial` (`0.5` in Method a, `0` in strict count):** **`10` items** (`M1.1`, `M2.3`, `M3.1`, `M4.1`, `M4.3`, `M7.1`, `TD.2`, `TD.3`, `TD.4`, `TD.6`).
- **`Not started` (`0.0`):** **`24` items**.

```text
Method (b) Strict Simple Count = 4 / 38 = 10.5263% ≈ 10.53%
(Unweighted ratio if crediting Partial = 0.5: (4 + 10 × 0.5) / 38 = 9.0 / 38 = 23.68%)
```

### 5.3 Why Method (a) (`22.46%`) and Method (b) (`10.53%`) disagree

The **11.93 percentage-point gap** between Method (a) (`22.46%`) and strict Method (b) (`10.53%`) has two clear structural causes:
1. **Thin vertical-slice architecture (`10` `Partial` items):** Rather than completing one isolated module 100% before touching the next, the codebase implements a *working end-to-end prototype slice* (`file video` instead of `live camera`, `class severity` instead of `physical size + 100 sq yd`, `upload page` instead of `live WebSocket portal`, `74% mAP YOLO` instead of `85%+ fused CNN/heatmaps`). Strict Method (b) treats all `10` half-built items as `0`, whereas Method (a) awards `0.5` credit (`+13.15%` unweighted lift).
2. **Module weight concentration:** Module 3 carries the largest weight (`18%`) and holds half of all fully verified items (`M3.2`, `M3.4`), contributing `9.00%` by itself, whereas Module 6 (`5` items, `0%` done) is compressed into an `8%` weight.

---

## 6. Accuracy claim check (`85%+` proposal target vs. measured validation metrics)

**Proposal Claim (§6 Key Functionalities):** *"Processing of fabric roll in real time, in accordance with the frame rate of the cameras, to achieve a target accuracy of 85% or higher."*

**Plain Verdict:** **WE MISS THIS TARGET OVERALL (`73.97%` validation `mAP@0.5` vs. `85.0%`), AND `"accuracy"` vs. `mAP` cannot be directly equated without clarifying the proposal's metric definition.**

### 6.1 Measured YOLOv8n v2 validation breakdown (`ai/models/validation_metrics.json`, `210` val images)

| Class ID & Name | Val Images | Precision | Recall | Derived F1 | AP@0.5 | AP@0.5:0.95 | Meets `≥85%`? |
|---|---:|---:|---:|---:|---:|---:|---|
| `0: hole` | `38` | `75.50%` | `82.50%` | `78.85%` | **`87.12%`** | `57.19%` | **AP@0.5 only** (`P`, `R`, `F1` < `85%`) |
| `1: weave_error` | `68` | `47.15%` | `75.95%` | `58.18%` | `67.31%` | `44.32%` | **Misses** across all metrics |
| `2: stain` | `10` | `84.54%` | **`91.67%`** | **`87.96%`** | **`96.08%`** | `72.31%` | **Meets on Recall, F1, & AP@0.5** |
| `3: foreign_object` | `10` | `76.11%` | `81.82%` | `78.86%` | `79.94%` | `56.07%` | **Misses** (`AP@0.5` `-5.06%` short) |
| `4: crease` | `2` | `69.92%` | `66.67%` | `68.25%` | `66.50%` | `45.48%` | **Misses** (`n=2` statistically unreliable) |
| `5: edge_damage` | `2` | `84.65%` | `50.00%` | `62.87%` | `49.50%` | `19.80%` | **Misses badly** (`n=2`; missed both at `conf=0.25`) |
| `6: pattern_break` | `15` | `64.20%` | `73.08%` | `68.35%` | `71.36%` | `29.73%` | **Misses** across all metrics |
| `7–8: unmapped` | `0` | N/A | N/A | N/A | N/A | N/A | Untrained reserved IDs |
| **Overall / Macro** | **`210` total** *(incl. `65` normal)* | **`71.72%`** | **`74.53%`** | **`71.90%`** | **`73.97%`** (`mAP@0.5`) | **`46.41%`** (`mAP@0.5:0.95`) | **MISSES `85%` (`-11.03%` on `mAP@0.5`)** |

### 6.2 Metric mismatch & why proposal wording needs adjustment

1. **`mAP` ≠ Classification `"Accuracy"`:** In object detection, classical accuracy $(TP + TN)/(TP + TN + FP + FN)$ is undefined at the bounding-box level because true-negative background boxes ($TN$) are infinite. Standard detection benchmarks use **`mAP@0.5`**, **Precision**, **Recall**, and **F1**. Meanwhile, image-level binary accuracy (defective vs. defect-free image across all `210` validation images) has **not been computed**, and the `208`-image held-out `test` split has **not been run**.
2. **Weak-label drag on `weave_error`:** `rmshashi` supplies full-image bounding boxes (`weak supervision`), penalizing box IoU/precision (`47.15%`) even when YOLOv8 localizes the actual yarn fault tightly.
3. **Real-time camera-rate gap:** Local inference runs on CPU (`torch 2.13.0+cpu`) at ~`2–5` seconds per image / ~`2` FPS on video—not camera line rate (`25+` FPS).
4. **Recommended wording adjustment for FYP1 defense:** Present `87.1%` (`hole`) and `96.1%` (`stain`) `AP@0.5` honestly alongside overall `73.97%` validation `mAP@0.5`, explain the difference between detection `mAP@0.5` and classification accuracy, and formally scope the `≥85%` target for FYP2 to **`mAP@0.5 ≥ 85%` on strong-annotated primary defect classes (or binary defect-detection F1 ≥ 85%) on GPU hardware**.

---

## 7. Proposal-based 30% gap analysis & highest-ROI action plan

### 7.1 Gap summary
- **To reach `30.00%` on Method (a) (`22.46%` today):** Need **`+7.54` weighted percentage points** → achieved by **Tasks 1 + 2 below (`6.0` hours total: `5.0h` Zarwan + `1.0h` Kaynat → `31.13%`)**.
- **To reach `30.00%` on BOTH Method (a) AND strict Method (b) (`4/38 = 10.53%` today):** Need **`12 / 38 = 31.58%` (`+8` newly verified items)** → achieved by **Tasks 1–6 below (`18.5` hours; `20.0` hours with Task 7 Git/CI merge → `44.95%` Method a, `13/38 = 34.21%` strict Method b)**.

### 7.2 Ranked engineering tasks (ordered strictly by Method (a) `% points gained / hour`)

Every task below flips specific proposal sub-features to **`Working` / `Verified` (`1.0`)** backed by automated tests and aligns with Proposal **Table 4** ownership (`12.0h` Zarwan, `8.0h` Kaynat across all 7 tasks):

| Rank | Task & Concrete Verification | Owner Split | Effort | Items Flipped to `Working` | Method (a) Gain (`% pts / hr`) | New Method (a) | New Method (b) |
|---:|---|---|---:|---|---:|---:|---:|
| **1** | **ASTM D5430 Size/Severity 4-Point Engine + 50–100 sq yd Normalization + A/B/C Bands + Video Deduplication:** Extend `grading_engine.py` & `POST /api/analyze` with `fabric_width_inches`, `roll_length_yards`, `pixels_per_inch`, and `area_basis_sq_yd` (`50` or `100`); compute 1–4 pts from physical box inches + severity floor, normalize score, output Proposal **`Grade A / B / C`**, deduplicate tracked boxes across video frames by IoU, and add golden `pytest` cases. | **Zarwan** (`4.0h`) | `4.0h` | `M4.1`, `M4.2`, `M4.3` *(3 items)* | **`+6.00%`** (`1.50 %/hr`) | `28.46%` | `7 / 38` (`18.42%`) |
| **2** | **Roll Yield Percentage & Material Waste Calculator:** Implement `calculate_yield()` in `backend/app/services/report_service.py` (good vs. defective yardage, yield %, waste yards) + golden unit tests; add roll dimension inputs & Yield % summary card on `frontend/app/page.tsx`. | **Zarwan** (`1.0h`) + **Kaynat** (`1.0h`) | `2.0h` | `M5.1` *(1 item)* | **`+2.67%`** (`1.33 %/hr`) | **`31.13%`** *(>30% Method a)* | `8 / 38` (`21.05%`) |
| **3** | **Genuine Spatial Defect Heatmap Generation + UI Overlay Toggle:** Implement YOLOv8 feature-layer activation / Eigen-CAM heatmap extraction in `ai/inference/heatmap_generator.py` saving `heatmap.png` via `/api/results/{id}/heatmap.png` with peak-alignment unit tests; add Box / Heatmap / Split toggle in `frontend/app/page.tsx` *(Table 4: Zarwan M3)*. | **Zarwan** (`2.0h`) + **Kaynat** (`1.0h`) | `3.0h` | `M3.3` *(1 item)* | **`+3.60%`** (`1.20 %/hr`) | `34.73%` | `9 / 38` (`23.68%`) |
| **4** | **2D Digital Roll Defect Map & Mapping Logs:** Emit normalized `(width_pct, yardage_pos, class_name, points)` defect-map coordinates in `/api/analyze` and build an interactive SVG **Digital Fabric Roll Defect Map** + log table in `frontend/components/dashboard/` *(Table 4: Kaynat M4)*. | **Kaynat** (`3.0h`) | `3.0h` | `M4.4` *(1 item)* | **`+3.00%`** (`1.00 %/hr`) | `37.73%` | `10 / 38` (`26.32%`) |
| **5** | **Automated Roll Quality Report Page & Printable/CSV Client Export:** Implement `GET /api/reports` reading saved local roll analyses in `report_service.py` and build `frontend/app/(dashboard)/reports/page.tsx` with navigation header, roll/machine summary, ASTM 4-point score, A/B/C grade, yield %, and CSV/print export + contract tests *(Table 4: Kaynat M7)*. | **Kaynat** (`3.0h`) + **Zarwan** (`1.0h`) | `4.0h` | `M7.2` *(1 item)* | **`+4.00%`** (`1.00 %/hr`) | `41.73%` | `11 / 38` (`28.95%`) |
| **6** | **Edge ROI Selection & Coordinate Back-Projection:** Implement `edge/roi_selector.py` (`x, y, w, h` fabric crop validation, JSON config persistence, box back-projection to full frame, visible ROI border on annotated media) wired into `analyze_upload.py` & `stream_handler.py` with unit tests *(Table 4: Zarwan M1)*. | **Zarwan** (`2.5h`) | `2.5h` | `M1.4` *(1 item)* | **`+2.50%`** (`1.00 %/hr`) | `44.23%` | **`12 / 38` (`31.58%`)** *(>30% Both!)* |
| **7** | **Git Branch Hygiene, AI CI Job & PR Merges:** Commit work cleanly on `features/zarwan` and `features/kaynat`, add AI `unittest` suite (`test_detection.py`, `test_colab_notebook.py`, fixture tests) to `.github/workflows/ci.yml`, and merge both feature PRs into `dev` with passing CI *(Table 4: Zarwan DevOps)*. | **Zarwan** (`1.5h`) | `1.5h` | `TD.6` *(1 item)* | **`+0.71%`** (`0.48 %/hr`) | **`44.95%`** | **`13 / 38` (`34.21%`)** |

### 7.3 Cheap "vanity / fake-progress" tasks explicitly EXCLUDED from the plan

The following shortcuts look tempting before an evaluation because they take minutes to type, **but they create fake or broken behavior with zero technical validity and are excluded:**
1. **Adding `cv2.cvtColor(..., COLOR_BGR2GRAY)` or `cv2.GaussianBlur()` in front of `best.pt` (`M1.2`, `M1.3`):** `best.pt` was trained on unblurred 3-channel RGB/BGR images; feeding blurred or 3×-duplicated grayscale tensors into it without retraining degrades `stain` and fine `weave_error` detection.
2. **Drawing radial Gaussian blobs over YOLO box centers and calling them "AI Heatmaps" (`M3.3`):** Synthesizing a colored oval from `(x1, y1, x2, y2)` adds zero neural feature-map interpretability and is trivially exposed on inspection.
3. **Hardcoding Recharts mock arrays, fake `Machine-01` failure percentages, or `localStorage` fake login role switchers (`M5.2`, `M5.3`, `M7.3`, `AD.1`):** Violates `docs/Rules.md` ("Hidden controls are not access control; never fabricate metrics") and fails under live questioning.
4. **Adding unused SQLAlchemy table classes or booting empty Postgres/Mongo containers not wired to `/api/analyze` (`AD.2`, `AD.3`):** Dead ORM models with zero reads/writes provide zero persistence.
5. **Lowering `--conf` from `0.25` to `0.01` to claim higher recall (`M3.5`):** Floods images with false positives without changing `mAP@0.5` (`73.97%`).

---

## 8. Unsupported proposal claims & known technical risks

Before presenting to the FYP1 committee, the team must be prepared on every claim in `FabriX-QA FYP Proposal Final.docx` that **cannot currently be supported** plus active runtime risks:

1. **Unsupported Claim — `"Target accuracy of 85% or higher"` at real-time camera frame rates (§6):** Current overall validation `mAP@0.5` is **`73.97%`** (`mAP@0.5:0.95 = 46.41%`) on CPU (~`0.2–2` FPS), with `edge_damage` at **`49.50%` AP@0.5** (`only 2 validation images`, missed at `conf=0.25`) and `crease` on **`2 validation images`**.
2. **Unsupported Claim — `"International 4-point grading system... Grade A, B, or C per 50–100 sq yd"` (Abstract, §3, §7 M4, §12):** Current `demo-v1` grading uses class-only placeholder points (`1–4`), outputs `A/B/C/D` on raw sums without area normalization, and **does not deduplicate video frames** (counting the same defect repeatedly across 28 frames to produce `52` points / `Grade D`).
3. **Unsupported Claim — `"Golden sample calibration"` & `"Web scraping for Golden Samples"` (§7 M2, §8, §11, §12):** Zero golden-sample calibration or web-scraped patterns exist; rare classes (`crease` `88%`, `edge_damage` `82%`) rely on procedural OpenCV synthetic defects (`synthetic_defects.py`) over ZJU normal backgrounds.
4. **Unsupported Claim — `"We visited the textile industry and conducted interviews"` & `"VIA custom labeling"` (§11, §17):** No interview records, factory imagery, or VIA-annotated custom images exist in the repository (`Phases.md` marks stakeholder interviews incomplete).
5. **Unsupported Claim — `"Predict the fault in a machine / identify which specific parts are failing"` (§5, §7 M5, §16):** No machine logs exist, and camera-only cloth imagery without loom telemetry can correlate defect recurrence by machine/shift—not diagnose specific mechanical part failures directly.
6. **Unsupported Claim — Live alerts, RBAC, Postgres/Mongo/Redis, & Cloud hosting (§7 M6–M7, §9):** Zero auth, DB persistence, WebSockets, SMS/email alerts, or cloud infrastructure are implemented yet.
7. **Operational Risk — Unbalanced Git History vs. Table 4:** All commits and uncommitted demo files sit on `features/zarwan`; `features/kaynat` has zero independent commits despite Table 4 assigning Kaynat core M1/M2/M3/M4/M6/M7 deliverables.
8. **Operational Risk — Windows Cold-Start `cv2.pyd` Scan & Missing Colab Metadata:** First cold boot on Windows triggered a transient Application Control `ImportError` on `cv2` (`HTTP 500`) before passing `24/24` on retry; always run the pre-demo warmup below. Also, Colab `run_metadata.json` / `results.csv` remain absent from the repo, leaving historical v1 `inf` box loss unresolved.

---

## 9. 5-minute live demo script (verified commands & honest talking points)

> **Mandatory Pre-Demo Warmup (Run 5 minutes before examiners enter):**  
> Preloads `cv2.pyd`, PyTorch, and `best.pt` so Windows Application Control does not block or delay the first live click:
> ```powershell
> Set-Location 'C:\FabriX-QA FYP'
> .\ai\venv\Scripts\python.exe -c "from ai.inference.run_detection import FabricDetector; d = FabricDetector(); print('Warmup OK:', d.sha256[:12])"
> ```

**Terminal 1 — FastAPI Backend (`127.0.0.1:8000`):**
```powershell
Set-Location 'C:\FabriX-QA FYP'
.\backend\venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

**Terminal 2 — Next.js Frontend (`127.0.0.1:3000`):**
```powershell
Set-Location 'C:\FabriX-QA FYP\frontend'
npm run dev -- --hostname 127.0.0.1 --port 3000
```

1. **`0:00–1:00` — Scope & Gantt Alignment:** Open `http://localhost:3000`. Note that on the Proposal's Table 5 Gantt Chart, Months 1–6 cover Requirements, Dataset Engineering, Preprocessing, and initial YOLO/CNN Modeling—all of which are working—plus an early end-to-end backend/UI slice ahead of Month 8 schedule. Cite exact dataset numbers (`96,885` audited raw images across 5 datasets → `156,761` leak-checked outputs, native 256×256 AITEX tiling).
2. **`1:00–1:45` — Live API & Test Proof:** Show `http://localhost:8000/docs` → execute `GET /health` (`200 OK`) and show the typed `POST /api/analyze` schema backed by `60` passing automated tests (`24` backend, `34` AI, `2` frontend).
3. **`1:45–3:15` — Real Image Detection:** On `http://localhost:3000`, upload `C:\FabriX-QA FYP\ai\datasets\processed\images\val\tilda_400_3bbae27482699754e661.jpg` and click **Analyze sample**. Point out the real `stain` detection (`91.2%` confidence, pixel box `3, 216, 70, 285`), **AP@0.5 of `96.1%` on stains / `87.1%` on holes (`74.0%` overall validation `mAP@0.5`)**, SHA-256 checkpoint provenance, and the explicit `PROVISIONAL GRADING` badge (`2` pts, Grade `A` under `demo-v1` while ASTM D5430 physical sizing is scheduled next).
4. **`3:15–4:30` — Annotated Video Playback:** Upload `C:\FabriX-QA FYP\artifacts\inference_v2\real_validation_slideshow.avi`, click **Analyze sample**, play the browser-decoded VP8/WebM output (`28` frames, `26` observations), and proactively point out the warning banner explaining why frame-to-frame defect deduplication and ROI cropping are the immediate Phase 3 engineering step.
5. **`4:30–5:00` — Validation Safety & FYP2 Plan:** Note strict input rejection (`415`/`422` on corrupt/oversized files) and close with the FYP2 roadmap (ASTM D5430 area normalization + defect map, heatmaps + anomaly detector, Postgres/Mongo persistence, RBAC, and Twilio/SMTP alerts). Stop both terminals afterward with `Ctrl+C`.

---

## 10. Previous audit (without proposal — preserved for comparison)

In the initial audit conducted earlier on `2026-11-30` before `docs/FabriX-QA FYP Proposal Final.docx` was added to `docs/`, completion was scored against `docs/PRD.md`, `docs/Architecture.md`, and `docs/Phases.md` using qualitative module completion estimates:

| Rubric Component | Weight | Previous Completion (vs. `PRD.md`) | Previous Weighted Score | Proposal-Based Method (a) Score | Delta (`Proposal − PRD`) | Reason for Change |
|---|---:|---:|---:|---:|---:|---|
| **Module 1:** Edge Stream & Pre-Processor | `10%` | `40.00%` | `4.00%` | **1.25%** | `-2.75%` | Proposal requires noise reduction (`0%`), grayscale (`0%`), and ROI (`0%`); offline dataset prep moved to `TD.1`. |
| **Module 2:** Pattern & Anomaly Detector | `12%` | `20.00%` | `2.40%` | **1.50%** | `-0.90%` | Proposal requires Golden Sample calibration (`0%`) and weave-density analysis (`0%`), which `PRD.md` omitted. |
| **Module 3:** Deep Learning Defect Classifier | `18%` | `55.00%` | `9.90%` | **9.00%** | `-0.90%` | Proposal commits to heatmaps (`0%`) and `≥85%` real-time accuracy (`73.97%` val `mAP@0.5` misses target). |
| **Module 4:** Digital Grading & 4-Point Engine | `12%` | `25.00%` | `3.00%` | **3.00%** | `0.00%` | `1.0 / 4` proposal sub-features (`M4.1` & `M4.3` Partial; `50–100 sq yd` & `Defect Map` Not started) = `25%`. |
| **Module 5:** Data Science & Yield Analytics | `8%` | `0.00%` | `0.00%` | **0.00%** | `0.00%` | Unchanged (`0 / 3` proposal sub-features). |
| **Module 6:** Smart Alerting & Notifications | `8%` | `0.00%` | `0.00%` | **0.00%** | `0.00%` | Unchanged (`0 / 5` proposal sub-features). |
| **Module 7:** Dashboard & Reporting Portal | `12%` | `25.00%` | `3.00%` | **2.00%** | `-1.00%` | `0.5 / 3` proposal sub-features (`16.67%`): live monitoring Partial, automated reports & role portals `0%`. |
| **Auth/RBAC + Database** | `10%` | `0.00%` | `0.00%` | **0.00%** | `0.00%` | Unchanged (`0 / 3` items). |
| **Testing / Deployment / Docs** | `10%` | `60.00%` | `6.00%` | **5.71%** | `-0.29%` | `4.0 / 7` items (`57.14%`): Proposal §9 adds `AWS/Azure` cloud hosting (`0%`). |
| **TOTAL** | **100%** | — | **28.30%** | **22.46%** *(Method b: **10.53%**)* | **`-5.84%`** | Proposal contains explicit sub-features & targets that `PRD.md` had dropped or deferred. |

### Verification summary carried forward (all executed on `2026-11-30`)
- **Backend (`backend/venv`, Python `3.12.14`):** `pip check` PASS; `ruff check .` PASS; `black --check .` PASS (`32` files); default `pytest` **`21 passed, 3 skipped`** (`2.00s`); `FABRIX_REAL_TESTS=1` `pytest` **`24 passed, 0 failed`** on Retry #1 (`13.20s`, after initial Windows Application Control cold-scan on `cv2.pyd`).
- **AI & Edge (`ai/venv`, Python `3.12.14`):** `pip check` PASS; `ruff` & `black --check` PASS (`23` files); `ai/models/best.pt` (`6,252,970` B, SHA-256 `d13aa10c...`) verified; `unittest` **`34 passed, 0 failed`** (`5` inference, `6` notebook, `23` preprocessing); sample detection on `val/tilda_400_3bbae27482699754e661.jpg` returned `stain` (`0.91234`).
- **Frontend (`Node v24.18.0`, `Next.js 16.3.3`):** `npm run lint` PASS; `npm run build` PASS (`8/8` routes); `analysis.test.mjs` **`2 passed, 0 failed`**; live `uvicorn` + `next dev` HTTP `/health`, `/`, `/api/analyze`, and annotated PNG fetch all returned `200 OK`; Docker Compose `config` PASS, Docker daemon runtime **not verified** (Linux engine offline).

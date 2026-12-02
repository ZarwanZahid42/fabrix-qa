# FabriX-QA Development Phases

**Last updated:** 2026-12-02
**Current state:** Prototype v2 detector, persistent warm NDJSON AI worker, Warm Linen & Terracotta single-page inspection workspace, and v3 dataset/evaluation/Colab preparation tooling (Tasks 1–7) implemented and verified locally; v3 dataset rebuild, extra stain/printed-pattern data acquisition, retraining, full phase exit gates, and Phase 1 product decisions remain open
**Legend:** `[ ]` not complete, `[x]` complete

A checkbox is complete only when its artifact exists, relevant verification passes, and Memory plus affected docs reflect reality.

## Foundation scaffold (completed)

- [x] Create frontend, backend, AI, edge, Docker, and docs boundaries.
- [x] Add minimal buildable Next.js and FastAPI entry points without product features.
- [x] Add purpose-only placeholders for planned implementation modules.
- [x] Pin current Python 3.12 backend and AI/CV dependencies.
- [x] Add local PostgreSQL/MongoDB Docker Compose scaffold.
- [x] Add comprehensive `.gitignore` and `.env.example`.
- [x] Establish PRD, architecture, rules, phases, design, and memory baselines.
- [x] Add and validate `.github/workflows/ci.yml` with passing Python 3.12 backend and Node.js 22 frontend checks on the feature branch.

## External repository administration (manual follow-up)

- [ ] After the workflow is merged, configure GitHub rulesets for `main` and `dev` to require the exact `backend` and `frontend` checks. This must be done manually in GitHub settings and was not part of feature-branch scaffolding.

## Phase 1 — Requirements & Design

**Goal:** remove product ambiguity before feature code and establish measurable acceptance criteria.

- [ ] Interview/validate workflows with an operator, maintenance stakeholder, and manager proxy.
- [ ] Select and cite the applicable four-point inspection standard or buyer specification.
- [ ] Validate defect-size point rules, units, repeated/edge defect treatment, and maximum points.
- [ ] Define configurable A/B/C/D thresholds separately from four-point scoring.
- [x] Define and disclose the explicitly authorized local `demo-v1` placeholder policy, API contract and operating limits; this does not complete standard/buyer-policy validation above.
- [ ] Define and validate the yield-loss formula and required production inputs.
- [ ] Produce the complete Operator/Maintenance/Manager permission matrix.
- [ ] Define roll, line, camera, inspection, event, alert, and audit lifecycle/state diagrams.
- [ ] Finalize API and versioned WebSocket event contracts.
- [ ] Finalize PostgreSQL entities and MongoDB media-document ownership/retention.
- [ ] Decide JWT access/refresh/revocation approach and threat model.
- [x] Audit the five local datasets for licensing evidence/gaps, fabric relevance, class coverage, imbalance, and exact-duplicate leakage risks; record the authorized academic-use scope in the dataset README.
- [ ] Archive missing source license/download-version evidence; validate near-duplicate and unseen-roll evaluation policy before model-quality claims.
- [ ] Define annotation guidelines for hole, stain, weave error, and pattern break.
- [x] Implement the authorized source-image 80/10/10 split, with exact duplicates grouped and augmentation confined to training.
- [ ] Establish stronger roll/source-held-out evaluation where provenance permits; the current image split does not prove unseen-roll generalization.
- [ ] Name evaluation hardware and set evidence-based accuracy/latency/FPS targets.
- [ ] Create dashboard wireframes and conduct a short usability review.
- [ ] Define automated test strategy, fixtures, coverage targets, and traceability matrix.
- [ ] Review and approve PRD, Architecture, and Design baselines as a two-person team.

**Exit gate:** requirements, scoring policy, contracts, data plan, wireframes, and measurable acceptance criteria are reviewed and no critical ambiguity blocks implementation.

## Phase 2 — AI & Vision Development

**Goal:** build and evaluate a reproducible offline computer-vision pipeline.

- [x] Create source/output manifests, checksums, researched taxonomy, attribution references, documented rights gaps, and reproducible preparation instructions for the approved academic dataset copies.
- [ ] Complete source license/version archival; do not infer commercial rights from preprocessing approval.
- [x] Implement annotation conversion and validation, including source-specific mask handling and documented TILDA reconciliation.
- [x] Implement offline 640x640 letterboxing and synchronized Albumentations transforms; preserve thin positive masks during downsampling.
- [x] Implement and validate AITEX-only 256x256 overlapping tiles, source-grouped splits, mask-derived local boxes and capped background sampling; retain unknown-localization strips as classification-only.
- [ ] Implement live ROI integration and evaluate the tiled input protocol's accuracy before making model-quality claims.
- [x] Add deterministic source-image splits and exact-duplicate/parent leakage checks.
- [x] Initial build: decode and validate 156,305 generated images/labels/masks, inspect 25 source examples, run nine regression tests, and load both dataset configurations with Ultralytics (complete semantic scan, bounded binary loader smoke test). See Memory for the subsequent AITEX tiling build and current counts.
- [x] AITEX tiling follow-up: rebuild only AITEX to 530 outputs, verify unchanged other-source outputs, recheck all 156,371 active images/labels/masks, inspect five tiled AITEX examples, pass 12 regression tests and updated Ultralytics loading. Eight pre-existing TILDA subpixel boxes remain documented and unchanged; no accuracy claim is implied.
- [x] Author the nine-cell Colab YOLOv8n baseline-v1 notebook with local syntax/schema/preflight checks, editable Drive paths, class/synthetic counts, conservative pretrained configuration, validation reporting and persistent checkpoints.
- [x] Record Zarwan's reported v1 Colab completion and validation metrics, including edge failure and nonfinite-loss limitations; no independent artifact verification is implied.
- [x] Standardize the notebook ZIP variable; revise and regenerate only 164 synthetic edges; inspect visual comparisons; pass the exhaustive label audit, full 156,761-image verification, Ultralytics loading and 29 local regression tests. No training-stability or accuracy improvement claim is implied.
- [ ] Reconcile Colab run metadata/dataset lineage and historical nonfinite loss; successful prototype inference alone does not prove training-loss stability.
- [x] Train and adopt YOLOv8n baseline v2 for the prototype, with supplied checkpoint/validation report, exact class-map verification and real image/video smoke inference. Further tuning and production acceptance remain separate.
- [x] Implement shared checkpoint-backed image inference and annotated local file-video processing; verify actual boxes visually, frame accounting/FPS and five boundary/IO tests.
- [x] Implement and verify disclosed train-only synthetic crease/edge_damage/foreign_object augmentation: 390 tagged examples, exact insertion-mask YOLO boxes, real-data/held-out preservation checks, configurable reproducible quotas and 19 passing preprocessing regression tests. See Memory and dataset README for counts and verification scope.
- [x] Implement v3 dataset/evaluation preparation tooling and Colab v3 notebook (Tasks 1–6): offline per-class/per-source confusion-matrix evaluator (`ai/evaluation/confusion_matrix.py`), MVTec physical-subtype remap with configurable `cut`/`bent`/`broken` detector exclusion (leaving `pattern_break` with zero real samples), config-driven `SOURCE_REGISTRY` (`--extra-sources`, tested on stand-in fixtures because Kaggle Fabric Stain Dataset is not yet downloaded), cross-source exact-duplicate and diversity auditor (`ai/preprocessing/audit_sources.py`), `rmshashi` weak-box detector exclusion plus class-balance caps (`detector_train.txt`), and `colab_train_yolo.ipynb` v3 candidate (`baseline_v3_` run naming, `detector_train.txt` support, AMP/AdamW unchanged, Drive provenance file checks/printing); pass 35 offline AI unit tests (`1` evaluation + `27` preprocessing + `7` notebook), Ruff, and Black. No v3 dataset rebuild, retraining, or accuracy improvement is claimed yet.
- [ ] Rebuild the v3 dataset into a fresh output directory (optionally after downloading vetted stain and printed-pattern sources), run v3 Colab training, and compare a real-only strong-label baseline against a controlled synthetic-augmentation ablation on identical real held-out sets; disclose proxy/domain bias and scarce independent rare-class evidence.
- [ ] Select and train the CNN classifier architecture.
- [ ] Train and calibrate the convolutional autoencoder anomaly model.
- [ ] Select and validate the heatmap/localization method.
- [ ] Define and calibrate detector/classifier/autoencoder fusion.
- [ ] Implement typed inference result contracts and model provenance.
- [ ] Evaluate per-class precision, recall, F1, mAP@0.5, mAP@0.5:0.95, confusion matrix, and calibration.
- [ ] Evaluate anomaly detection separately with appropriate ROC/PR metrics.
- [ ] Benchmark preprocessing/inference latency and throughput on named hardware.
- [ ] Perform qualitative error analysis across fabrics, lighting, and defect sizes.
- [ ] Freeze a reproducible candidate model bundle and document limitations.

**Exit gate:** a versioned offline pipeline meets the approved evidence threshold without test-set leakage and can reproduce evaluation results from documented inputs.

## Phase 3 — Edge & Logic Integration

**Goal:** process bounded live/recorded streams, persist evidence, and calculate auditable roll outcomes.

- [x] Implement deterministic provisional class-based grading, zero-input/combination/boundary/invalid-input tests; keep genuine four-point and normalized grades below pending.
- [x] Implement synchronous `POST /api/analyze` through the separate AI environment, real image/video annotation, bounded input handling, typed results and restricted annotated-media URLs; verify actual checkpoint integration.
- [x] Harden local `POST /api/analyze` upload reliability (Task 7): lazy persistent warm NDJSON AI worker (`--worker`) serialized under a 15-second lock wait (`409` on timeout), 3-attempt startup retry distinguishing OS-level Windows `WinError 4551` / Application Control blocks (`503`, reduced cold-import exposure rather than removed OS policy) from internal errors (`500` with `request_id`), crash auto-restart, `120s` per-job timeout reset, clean lifespan shutdown, 24h startup `artifacts/demo/<uuid>` cleanup, `1e-3` px float box clamping, and `InputValidationError` (`422`); pass 29 backend real-mode tests (including 20 sequential + 5 concurrent same-image uploads) and 7 AI inference tests.

- [ ] Implement source lifecycle, reconnect, timestamps, frame IDs, and bounded backpressure.
- [ ] Implement ROI selection, validation, coordinate transforms, and persistence.
- [ ] Integrate edge frames with the frozen inference contract.
- [ ] Add PostgreSQL migrations and async persistence.
- [ ] Add MongoDB media-document persistence and retention status.
- [ ] Implement stable IDs, idempotent writes, partial-failure status, and reconciliation.
- [ ] Implement versioned four-point score contributions and golden calculation tests.
- [ ] Implement configurable A/B/C/D grade mapping and boundary tests.
- [ ] Implement documented yield-loss calculation and validation.
- [ ] Implement roll start/progress/completion lifecycle.
- [ ] Implement JWT authentication and deny-by-default RBAC.
- [ ] Implement versioned native WebSocket event envelopes and authenticated connections.
- [ ] Implement alert policy evaluation, cooldown/deduplication, Twilio, and email adapters.
- [ ] Add audit events for auth, policy, grade correction, user, and export actions.
- [ ] Run camera/video → AI → both databases → grade → WebSocket integration tests.
- [ ] Test camera, database, client, and notification failure recovery.

**Exit gate:** a representative stream produces traceable, deduplicated defect events and an auditable roll grade while recovering safely from tested failures.

## Phase 4 — Fullstack & Dashboard

**Goal:** deliver the role-gated website workflow from live monitoring through reports.

- [x] Build and browser-verify the separately authorized single-page local demo (updated with the Warm Linen & Terracotta light/dark inspection workspace): file upload with thumbnail/dimension preview, 3-step progress checklist, real annotated image/playable video, `Boxes`/`Heatmap`/`Original` + `Zoom 1.5x` views, dismissible false-positive defect pills with `Undo` and live `demo-v1` grade recalculation, 2D spatial defect map, operator approval/export, session history strip, keyboard shortcuts, and loading/error/empty states; no login or multi-route navigation.
- [x] Add typed runtime response parsing, live recalculation/spatial-map/export helpers, non-JSON error guarding, file-input re-selection reset, in-flight button disablement, and 7 local contract/recalculation/fetch tests (`tests/analysis.test.mjs`) for this demo; pass frontend lint/build. This does not complete production role-based E2E coverage below.

- [ ] Build accessible login/logout/session-expiry flows.
- [ ] Build role-aware navigation backed by server authorization.
- [ ] Build the operations overview and line/roll status.
- [ ] Build live defect feed with heatmap/media inspection.
- [ ] Handle connected, reconnecting, stale, disconnected, empty, loading, and error states.
- [ ] Build four-point score, A/B/C/D grade, and yield-loss summaries with units/provenance.
- [ ] Build Recharts grade, defect-rate/type, and yield-loss trends.
- [ ] Build alert history, acknowledgement, and delivery-status workflows.
- [ ] Build manager roll history, filters, report detail, and export.
- [ ] Build authorized user/role and quality-policy administration.
- [ ] Provide accessible table/text alternatives for important chart information.
- [ ] Add frontend validation, typed API/event parsing, and safe error handling.
- [ ] Add component, integration, and role-based end-to-end tests.
- [ ] Conduct operator/maintenance/manager usability walkthroughs and record changes.

**Exit gate:** each role can complete approved website workflows with correct authorization, understandable live state, and accessible evidence.

## Phase 5 — Testing & Optimization

**Goal:** prove quality, harden deployment, and prepare an honest faculty demonstration.

- [ ] Complete the requirements-to-test traceability matrix.
- [ ] Pass backend Ruff, Black, pytest, migration, and security checks.
- [ ] Pass frontend lint, production build, accessibility, and end-to-end checks.
- [ ] Run full held-out AI evaluation and document confidence intervals/limitations.
- [ ] Benchmark sustained end-to-end FPS, latency percentiles, CPU/GPU/RAM, and queue depth.
- [ ] Optimize only measured bottlenecks and record before/after evidence.
- [ ] Run RBAC, JWT, input-validation, secrets, dependency, and WebSocket security review.
- [ ] Test notification retry/deduplication without sending from CI.
- [ ] Test backup/restore and cross-store reconciliation.
- [ ] Build production-ready immutable images, health checks, limits, TLS, and secret handling.
- [ ] Test failure/recovery for camera, AI, PostgreSQL, MongoDB, providers, and browser reconnect.
- [ ] Conduct final usability and faculty-demo rehearsals.
- [ ] Produce final technical report, architecture diagrams, experiment appendix, user guide, and demo video.
- [ ] Record known limitations, ethical considerations, and future work.
- [ ] Merge through protected PRs only after one approval and passing CI.

**Exit gate:** the reproducible release passes the agreed acceptance suite, deployment/recovery checks, and an evidence-based demonstration with no fabricated claims.

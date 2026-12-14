"""Bounded persistent warm AI worker bridge with ASTM D5430-13 single & roll-batch grading."""

from __future__ import annotations

import atexit
import json
import logging
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Literal, TextIO

from fastapi import HTTPException, UploadFile

from app.core.security import UserRole, enforce_preset_permission
from app.schemas.analysis import (
    AnalysisResponse,
    Detection,
    GradingPreset,
    RollAnalysisResponse,
    RollFrameResult,
)
from app.services import (
    baseline_service,
    history_service,
    machine_report_service,
    preprocessing_service,
)
from app.services.grading_engine import evaluate_inspection, evaluate_roll_inspection

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = ROOT / "artifacts/demo"
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_ROLL_FRAMES = 24
LOCK = threading.Lock()
LOCK_TIMEOUT_SECONDS = 15.0
STARTUP_MAX_ATTEMPTS = 3
STARTUP_BACKOFF_SECONDS: tuple[float, ...] = (0.25, 0.5)
WORKER_STARTUP_TIMEOUT_SECONDS = 60.0
WORKER_JOB_TIMEOUT_SECONDS = 120.0
ARTIFACT_MAX_AGE_SECONDS = 24 * 3600
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".webm"}
UUID_HEX_RE = re.compile(r"^[0-9a-f]{32}$")


class _WorkerDiedError(RuntimeError):
    """Raised when the persistent AI worker exits or closes stdout unexpectedly."""


class _PersistentWorker:
    """Manage one child process speaking newline-delimited JSON over stdin/stdout."""

    def __init__(self, command: list[str]) -> None:
        self.process = subprocess.Popen(
            command,
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        self.stdout_queue: queue.Queue[str | None] = queue.Queue()
        self._stderr_lines: deque[str] = deque(maxlen=200)
        self._stderr_lock = threading.Lock()
        self.ready_info: dict = {}
        assert self.process.stdout is not None and self.process.stderr is not None
        threading.Thread(
            target=self._pump_stdout,
            args=(self.process.stdout,),
            daemon=True,
        ).start()
        threading.Thread(
            target=self._pump_stderr,
            args=(self.process.stderr,),
            daemon=True,
        ).start()

    def _pump_stdout(self, stream: TextIO) -> None:
        try:
            for line in iter(stream.readline, ""):
                self.stdout_queue.put(line)
        except (OSError, ValueError):
            pass
        finally:
            self.stdout_queue.put(None)

    def _pump_stderr(self, stream: TextIO) -> None:
        try:
            for line in iter(stream.readline, ""):
                with self._stderr_lock:
                    self._stderr_lines.append(line)
        except (OSError, ValueError):
            pass

    def is_alive(self) -> bool:
        return self.process.poll() is None

    def stderr_tail(self) -> str:
        with self._stderr_lock:
            return "".join(self._stderr_lines).strip()

    def readline(self, timeout: float) -> str:
        item = self.stdout_queue.get(timeout=timeout)
        if item is None:
            time.sleep(0.02)
            raise _WorkerDiedError(
                f"returncode={self.process.poll()} stderr={self.stderr_tail()}"
            )
        return item

    def send(self, payload: dict) -> None:
        if self.process.stdin is None or not self.is_alive():
            raise _WorkerDiedError(
                f"worker not running (returncode={self.process.poll()})"
            )
        try:
            self.process.stdin.write(json.dumps(payload) + "\n")
            self.process.stdin.flush()
        except (BrokenPipeError, OSError, ValueError) as exc:
            raise _WorkerDiedError(str(exc)) from exc

    def close(self, *, graceful: bool = True) -> None:
        if self.process.poll() is None:
            if graceful and self.process.stdin is not None:
                try:
                    self.process.stdin.write(json.dumps({"command": "shutdown"}) + "\n")
                    self.process.stdin.flush()
                    self.process.stdin.close()
                    self.process.wait(timeout=2.0)
                except (
                    BrokenPipeError,
                    OSError,
                    ValueError,
                    subprocess.TimeoutExpired,
                ):
                    pass
            if self.process.poll() is None:
                try:
                    self.process.kill()
                    self.process.wait(timeout=2.0)
                except (OSError, subprocess.TimeoutExpired):
                    pass
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream is not None:
                try:
                    stream.close()
                except (OSError, ValueError):
                    pass


_WORKER: _PersistentWorker | None = None


def ai_python() -> Path:
    """Resolve the separately installed AI runtime, never install at request time."""
    default = ROOT / (
        "ai/venv/Scripts/python.exe" if os.name == "nt" else "ai/venv/bin/python"
    )
    return Path(os.environ.get("FABRIX_AI_PYTHON", str(default))).resolve()


def worker_command() -> list[str]:
    """Return the reviewed local warm-worker command without a shell."""
    interpreter = ai_python()
    if not interpreter.is_file() or not (ROOT / "ai/models/best.pt").is_file():
        raise HTTPException(
            503, "AI environment or ai/models/best.pt is missing; see docs/Demo.md"
        )
    return [str(interpreter), "-m", "ai.inference.analyze_upload", "--worker"]


def _reset_worker_unlocked(*, graceful: bool = False) -> None:
    global _WORKER
    if _WORKER is not None:
        _WORKER.close(graceful=graceful)
        _WORKER = None


def shutdown_worker() -> None:
    """Cleanly terminate the warm AI worker on FastAPI shutdown or process exit."""
    acquired = LOCK.acquire(timeout=2.0)
    try:
        _reset_worker_unlocked(graceful=acquired)
    finally:
        if acquired:
            LOCK.release()


atexit.register(shutdown_worker)


def cleanup_old_artifacts(now: float | None = None) -> int:
    """Remove demo artifact UUID folders older than ARTIFACT_MAX_AGE_SECONDS."""
    if not ARTIFACTS.is_dir():
        return 0
    current = time.time() if now is None else now
    removed = 0
    for entry in list(ARTIFACTS.iterdir()):
        try:
            if not entry.is_dir() or not UUID_HEX_RE.fullmatch(entry.name):
                continue
            if current - entry.stat().st_mtime > ARTIFACT_MAX_AGE_SECONDS:
                shutil.rmtree(entry)
                removed += 1
        except OSError as exc:
            logger.warning("Skipping stale artifact cleanup for %s: %s", entry, exc)
    return removed


def _clean_partial_outputs(directory: Path, source: Path) -> None:
    """Clear partial worker outputs before a single crash-recovery retry."""
    if not directory.is_dir():
        return
    for item in list(directory.iterdir()):
        if item == source:
            continue
        try:
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()
        except OSError:
            pass


def _ensure_worker_unlocked(request_id: str, directory: Path) -> _PersistentWorker:
    """Start the warm AI worker lazily with bounded retries under LOCK."""
    global _WORKER
    if _WORKER is not None and _WORKER.is_alive():
        return _WORKER
    _reset_worker_unlocked(graceful=False)
    command = worker_command()
    attempt_logs: list[str] = []
    for attempt in range(1, STARTUP_MAX_ATTEMPTS + 1):
        candidate = _PersistentWorker(command)
        try:
            raw = candidate.readline(timeout=WORKER_STARTUP_TIMEOUT_SECONDS)
            handshake = json.loads(raw)
            if not isinstance(handshake, dict) or handshake.get("status") != "ready":
                raise _WorkerDiedError(f"Unexpected worker handshake: {raw!r}")
            candidate.ready_info = handshake
            _WORKER = candidate
            return candidate
        except (
            queue.Empty,
            _WorkerDiedError,
            OSError,
            json.JSONDecodeError,
            ValueError,
        ) as exc:
            diag = candidate.stderr_tail() or str(exc)
            candidate.close(graceful=False)
            attempt_logs.append(f"[attempt {attempt}/{STARTUP_MAX_ATTEMPTS}]\n{diag}")
            logger.warning(
                "AI worker startup attempt %d/%d failed (request_id=%s): %s",
                attempt,
                STARTUP_MAX_ATTEMPTS,
                request_id,
                diag,
            )
            if attempt < STARTUP_MAX_ATTEMPTS and STARTUP_BACKOFF_SECONDS:
                delay = STARTUP_BACKOFF_SECONDS[
                    min(attempt - 1, len(STARTUP_BACKOFF_SECONDS) - 1)
                ]
                if delay > 0:
                    time.sleep(delay)
    if directory.is_dir():
        (directory / "error.log").write_text(
            "\n\n".join(attempt_logs), encoding="utf-8"
        )
    logger.error(
        "AI worker failed to start after %d attempts (request_id=%s)",
        STARTUP_MAX_ATTEMPTS,
        request_id,
    )
    raise HTTPException(
        503,
        f"AI worker failed to start after {STARTUP_MAX_ATTEMPTS} attempts "
        f"(possible WinError 4551 / Application Control block); request_id={request_id}",
    )


def run_pipeline(source: Path, directory: Path, media_type: str) -> dict:
    """Dispatch one job to the warm worker under LOCK, restarting on worker death."""
    request_id = directory.name
    last_crash = ""
    for job_attempt in (1, 2):
        if job_attempt == 2:
            _clean_partial_outputs(directory, source)
            logger.warning(
                "AI worker died during request_id=%s; restarting and retrying once",
                request_id,
            )
        worker = _ensure_worker_unlocked(request_id, directory)
        try:
            worker.send(
                {
                    "request_id": request_id,
                    "source": str(source),
                    "directory": str(directory),
                    "media_type": media_type,
                }
            )
            raw_line = worker.readline(timeout=WORKER_JOB_TIMEOUT_SECONDS)
            message = json.loads(raw_line)
            if not isinstance(message, dict) or message.get("request_id") != request_id:
                raise _WorkerDiedError(f"Mismatched worker response: {raw_line!r}")
        except queue.Empty as exc:
            _reset_worker_unlocked(graceful=False)
            logger.error(
                "AI worker timed out after %.1fs; killed worker (request_id=%s)",
                WORKER_JOB_TIMEOUT_SECONDS,
                request_id,
            )
            raise HTTPException(
                504,
                f"Analysis exceeded {int(WORKER_JOB_TIMEOUT_SECONDS)} seconds; "
                f"try a shorter/smaller file (request_id={request_id})",
            ) from exc
        except (_WorkerDiedError, json.JSONDecodeError) as exc:
            last_crash = worker.stderr_tail() or str(exc)
            _reset_worker_unlocked(graceful=False)
            if job_attempt == 1:
                continue
            if directory.is_dir():
                (directory / "error.log").write_text(
                    f"[request_id={request_id}]\n{last_crash}", encoding="utf-8"
                )
            logger.error(
                "AI worker crashed repeatedly (request_id=%s): %s",
                request_id,
                last_crash,
            )
            raise HTTPException(
                500, f"Internal analysis error (request_id={request_id})"
            ) from exc

        status = message.get("status")
        if status == "ok" and isinstance(message.get("result"), dict):
            return message["result"]
        if status == "input_error":
            detail = str(
                message.get("detail")
                or "Media could not be decoded or processed; try another file"
            )
            raise HTTPException(422, detail)
        logger.error(
            "AI worker reported internal inference error (%s) for request_id=%s",
            message.get("error_type", "unknown"),
            request_id,
        )
        raise HTTPException(500, f"Internal analysis error (request_id={request_id})")
    raise HTTPException(500, f"Internal analysis error (request_id={request_id})")


def _validate_threshold_overrides(
    custom_grade_a_max: float | None,
    custom_grade_b_max: float | None,
    user_role: UserRole,
) -> None:
    if (
        custom_grade_a_max is not None or custom_grade_b_max is not None
    ) and user_role != "manager":
        raise HTTPException(
            403,
            "Forbidden: manager role required ('X-User-Role: manager') to override strictness thresholds.",
        )
    if (custom_grade_a_max is None) != (custom_grade_b_max is None):
        raise HTTPException(
            422,
            "Provide both custom_grade_a_max and custom_grade_b_max when overriding thresholds.",
        )
    if (
        custom_grade_a_max is not None
        and custom_grade_b_max is not None
        and custom_grade_b_max <= custom_grade_a_max
    ):
        raise HTTPException(
            422, "custom_grade_b_max must be strictly greater than custom_grade_a_max."
        )


def _save_upload_to_disk(file: UploadFile, source: Path) -> None:
    size = 0
    with source.open("xb") as destination:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_UPLOAD_BYTES:
                raise HTTPException(413, "File exceeds the 25 MiB demo limit")
            destination.write(chunk)
    if not size:
        raise HTTPException(422, "The uploaded file is empty")


def _build_warnings(
    *,
    grading_preset: GradingPreset,
    pixels_per_inch: float,
    fabric_width_inches: float,
    calibration_source: str,
    calibration_verified: bool,
    media_type: Literal["image", "video"],
    needs_review_count: int,
    track_alignment_warning: bool,
    track_alignment_message: str | None,
    weave_deviation_flag: bool,
    baseline_similarity_score: float | None,
    roll_frames_count: int = 1,
) -> list[str]:
    cal_note = (
        "ruler-calibrated physical scale"
        if calibration_verified
        else f"assumed/demo calibration ({calibration_source}; not physically verified)"
    )
    warnings: list[str] = [
        f"ASTM D5430-13 4-point grading ({grading_preset} preset) using {pixels_per_inch} px/in and {fabric_width_inches} in width ({cal_note}).",
        "Physical defect sizes, normalized 100 sq. yd points, and Clean Yield % remain provisional until calibrated against a physical ruler/reference in the camera frame.",
    ]
    if roll_frames_count > 1:
        warnings.append(
            f"Multi-image roll aggregation across {roll_frames_count} frames with ASTM D5430-13 max 4 penalty points per frame."
        )
    if media_type == "video":
        warnings.append(
            "Video observations are capped at 4 points per frame; temporal object tracking across frames is not yet enabled."
        )
    if needs_review_count > 0:
        warnings.append(
            f"{needs_review_count} low-confidence detection(s) (<45%) flagged for operator review."
        )
    if track_alignment_warning and track_alignment_message:
        warnings.append(track_alignment_message)
    if weave_deviation_flag:
        warnings.append(
            f"Weave texture deviation detected against Golden Sample baseline (similarity {baseline_similarity_score}%)."
        )
    return warnings


def _process_single_file_unlocked(
    file: UploadFile,
    *,
    extension: str,
    media_type: Literal["image", "video"],
    grading_preset: GradingPreset,
    pixels_per_inch: float | None,
    fabric_width_inches: float | None,
    inspected_length_inches: float | None,
    custom_grade_a_max: float | None,
    custom_grade_b_max: float | None,
    user_role: UserRole,
    stamp_frame_index: int | None = None,
) -> tuple[AnalysisResponse, Path]:
    """Execute pipeline, OpenCV preprocessing preview, baseline check, and ASTM scoring."""
    analysis_id = uuid.uuid4().hex
    directory = ARTIFACTS / analysis_id
    directory.mkdir(parents=True)
    source = directory / ("input" + extension)
    _save_upload_to_disk(file, source)

    started_at = time.perf_counter()
    result = run_pipeline(source, directory, media_type)
    raw_detections = result["detections"]
    defects = [
        Detection.model_validate(
            {**value, "frame_index": stamp_frame_index}
            if stamp_frame_index is not None
            else value
        )
        for value in raw_detections
    ]
    frames_processed = int(result["frames_processed"])

    image_width, image_height = baseline_service.read_media_dimensions(
        source, media_type
    )
    preprocessed_image_base64 = (
        preprocessing_service.generate_preprocessed_image_data_url(source, media_type)
    )
    grading, scored_detections, _ = evaluate_inspection(
        defects,
        grading_preset=grading_preset,
        pixels_per_inch=pixels_per_inch,
        fabric_width_inches=fabric_width_inches,
        inspected_length_inches=inspected_length_inches,
        image_width=image_width,
        image_height=image_height,
        frames_processed=frames_processed,
        media_type=media_type,
        custom_grade_a_max=custom_grade_a_max,
        custom_grade_b_max=custom_grade_b_max,
    )
    baseline_cfg, baseline_sim, weave_dev = baseline_service.compare_media_to_baseline(
        source, media_type
    )
    latency_ms = round(max(0.1, (time.perf_counter() - started_at) * 1000.0), 1)

    filename = "annotated.png" if media_type == "image" else "annotated.webm"
    if not (directory / filename).is_file():
        raise HTTPException(500, "Annotated output was not produced")

    warnings = _build_warnings(
        grading_preset=grading_preset,
        pixels_per_inch=grading.pixels_per_inch,
        fabric_width_inches=grading.fabric_width_inches,
        calibration_source=grading.calibration_source,
        calibration_verified=grading.calibration_verified,
        media_type=media_type,
        needs_review_count=grading.needs_review_count,
        track_alignment_warning=grading.track_alignment_warning,
        track_alignment_message=grading.track_alignment_message,
        weave_deviation_flag=weave_dev,
        baseline_similarity_score=baseline_sim,
    )

    response = AnalysisResponse(
        **grading.model_dump(),
        analysis_id=analysis_id,
        media_type=media_type,
        annotated_url=f"/api/results/{analysis_id}/{filename}",
        preprocessed_image=preprocessed_image_base64,
        detections=scored_detections,
        model_sha256=result["model_sha256"],
        frames_processed=frames_processed,
        counting_basis=(
            "image observations"
            if media_type == "image"
            else "frame observations (4-point frame-capped)"
        ),
        warnings=warnings,
        image_width=image_width,
        image_height=image_height,
        baseline_configured=baseline_cfg,
        baseline_similarity_score=baseline_sim,
        weave_deviation_flag=weave_dev,
        latency_ms=latency_ms,
        user_role=user_role,
    )
    (directory / "response.json").write_text(
        response.model_dump_json(indent=2), encoding="utf-8"
    )
    return response, source


def analyze_upload(
    file: UploadFile,
    *,
    grading_preset: GradingPreset = "standard",
    machine_id: str | None = None,
    inspected_by: str = "Shift Operator",
    shift: str = "Shift A",
    pixels_per_inch: float | None = None,
    fabric_width_inches: float | None = None,
    inspected_length_inches: float | None = None,
    custom_grade_a_max: float | None = None,
    custom_grade_b_max: float | None = None,
    user_role: UserRole = "operator",
) -> AnalysisResponse:
    """One request at a time; scores detections with ASTM D5430-13 4-point engine."""
    enforce_preset_permission(grading_preset, user_role)
    _validate_threshold_overrides(
        custom_grade_a_max, custom_grade_b_max, user_role=user_role
    )
    normalized_machine = machine_report_service.normalize_machine_id(machine_id)
    extension = Path(file.filename or "").suffix.lower()
    if extension not in IMAGE_EXTENSIONS | VIDEO_EXTENSIONS:
        raise HTTPException(415, "Choose a PNG/JPEG image or MP4/AVI/MOV/WebM video")
    if not LOCK.acquire(timeout=LOCK_TIMEOUT_SECONDS):
        raise HTTPException(409, "Analysis already in progress; wait and try again")
    try:
        media_type: Literal["image", "video"] = (
            "image" if extension in IMAGE_EXTENSIONS else "video"
        )
        try:
            response, _ = _process_single_file_unlocked(
                file,
                extension=extension,
                media_type=media_type,
                grading_preset=grading_preset,
                pixels_per_inch=pixels_per_inch,
                fabric_width_inches=fabric_width_inches,
                inspected_length_inches=inspected_length_inches,
                custom_grade_a_max=custom_grade_a_max,
                custom_grade_b_max=custom_grade_b_max,
                user_role=user_role,
            )
            assigned_roll_id = machine_report_service.make_roll_code(
                response.analysis_id
            )
            response = response.model_copy(
                update={
                    "roll_id": assigned_roll_id,
                    "machine_id": normalized_machine,
                    "shift": shift,
                    "inspected_by": inspected_by,
                }
            )
            (ARTIFACTS / response.analysis_id / "response.json").write_text(
                response.model_dump_json(indent=2), encoding="utf-8"
            )
            machine_report_service.record_faults_for_inspection(
                machine_id=normalized_machine,
                roll_code=assigned_roll_id,
                grade=response.grade,
                track_alignment_warning=response.track_alignment_warning,
                aligned_track_x=response.aligned_track_x,
                aligned_defect_count=response.aligned_defect_count,
                defect_counts={
                    name: entry.count
                    for name, entry in response.defect_breakdown_by_class.items()
                },
                detections=response.detections,
            )
            history_service.save_roll_inspection(response, roll_id=assigned_roll_id)
            return response
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Internal analysis failure")
            raise HTTPException(500, "Internal analysis error") from exc
    finally:
        file.file.close()
        LOCK.release()


def analyze_roll_uploads(
    files: list[UploadFile],
    *,
    grading_preset: GradingPreset = "standard",
    machine_id: str | None = None,
    inspected_by: str = "Shift Operator",
    shift: str = "Shift A",
    pixels_per_inch: float | None = None,
    fabric_width_inches: float | None = None,
    inspected_length_inches: float | None = None,
    custom_grade_a_max: float | None = None,
    custom_grade_b_max: float | None = None,
    user_role: UserRole = "operator",
) -> RollAnalysisResponse:
    """Analyze 1..N fabric images as frames of a single fabric roll under ASTM D5430-13."""
    try:
        enforce_preset_permission(grading_preset, user_role)
        _validate_threshold_overrides(
            custom_grade_a_max, custom_grade_b_max, user_role=user_role
        )
        normalized_machine = machine_report_service.normalize_machine_id(machine_id)
        if not files:
            raise HTTPException(
                422, "Upload at least one PNG/JPEG fabric image for roll analysis."
            )
        if len(files) > MAX_ROLL_FRAMES:
            raise HTTPException(
                422,
                f"Roll batch exceeds the {MAX_ROLL_FRAMES}-image demo limit.",
            )

        extensions: list[str] = []
        for upload in files:
            ext = Path(upload.filename or "").suffix.lower()
            if ext not in IMAGE_EXTENSIONS:
                raise HTTPException(
                    415,
                    "Roll batch analysis accepts PNG or JPEG fabric images only.",
                )
            extensions.append(ext)

        if not LOCK.acquire(blocking=False):
            raise HTTPException(409, "Another analysis is running; wait and try again")
        try:
            per_frame_len_override = (
                float(inspected_length_inches) / float(len(files))
                if inspected_length_inches is not None
                else None
            )

            frame_responses: list[AnalysisResponse] = []
            frame_sources: list[Path] = []
            frame_filenames: list[str] = []
            all_raw_detections: list[Detection] = []
            frame_dimensions: list[tuple[int | None, int | None]] = []

            for frame_idx, (upload, ext) in enumerate(
                zip(files, extensions, strict=True)
            ):
                safe_name = (
                    Path(upload.filename or f"frame_{frame_idx + 1}{ext}").name
                    or f"frame_{frame_idx + 1}{ext}"
                )
                single_res, source = _process_single_file_unlocked(
                    upload,
                    extension=ext,
                    media_type="image",
                    grading_preset=grading_preset,
                    pixels_per_inch=pixels_per_inch,
                    fabric_width_inches=fabric_width_inches,
                    inspected_length_inches=per_frame_len_override,
                    custom_grade_a_max=custom_grade_a_max,
                    custom_grade_b_max=custom_grade_b_max,
                    user_role=user_role,
                    stamp_frame_index=frame_idx,
                )
                frame_responses.append(single_res)
                frame_sources.append(source)
                frame_filenames.append(safe_name)
                frame_dimensions.append(
                    (single_res.image_width, single_res.image_height)
                )
                for det in single_res.detections:
                    all_raw_detections.append(
                        Detection(
                            class_name=det.class_name,
                            class_id=det.class_id,
                            confidence=det.confidence,
                            xyxy=det.xyxy,
                            frame_index=frame_idx,
                            time_seconds=det.time_seconds,
                        )
                    )

            roll_grading, all_scored, _, frame_summaries = evaluate_roll_inspection(
                all_raw_detections,
                grading_preset=grading_preset,
                pixels_per_inch=pixels_per_inch,
                fabric_width_inches=fabric_width_inches,
                inspected_length_inches=inspected_length_inches,
                image_width=frame_responses[0].image_width,
                image_height=frame_responses[0].image_height,
                frames_processed=len(files),
                frame_dimensions=frame_dimensions,
                media_type="image",
                custom_grade_a_max=custom_grade_a_max,
                custom_grade_b_max=custom_grade_b_max,
            )

            roll_frames: list[RollFrameResult] = []
            for frame_idx, (single_res, source, fname, summary) in enumerate(
                zip(
                    frame_responses,
                    frame_sources,
                    frame_filenames,
                    frame_summaries,
                    strict=True,
                )
            ):
                original_data_url = (
                    preprocessing_service.encode_original_image_data_url(
                        source, "image"
                    )
                )
                heatmap_data_url = (
                    preprocessing_service.generate_heatmap_image_data_url(
                        source, single_res.detections, "image"
                    )
                )
                roll_frames.append(
                    RollFrameResult(
                        frame_index=frame_idx,
                        analysis_id=single_res.analysis_id,
                        filename=fname,
                        frame_grade=summary.frame_grade,
                        frame_points=summary.frame_points,
                        raw_frame_points=summary.raw_frame_points,
                        points_per_100_sq_yds=summary.points_per_100_sq_yds,
                        detections=single_res.detections,
                        preprocessed_image=single_res.preprocessed_image,
                        heatmap_image=heatmap_data_url,
                        original_image=original_data_url,
                        annotated_url=single_res.annotated_url,
                        image_width=single_res.image_width,
                        image_height=single_res.image_height,
                        inspected_length_inches=single_res.inspected_length_inches,
                        baseline_configured=single_res.baseline_configured,
                        baseline_similarity_score=single_res.baseline_similarity_score,
                        weave_deviation_flag=single_res.weave_deviation_flag,
                        latency_ms=single_res.latency_ms,
                    )
                )

            baseline_cfg = any(f.baseline_configured for f in roll_frames)
            sims = [
                f.baseline_similarity_score
                for f in roll_frames
                if f.baseline_similarity_score is not None
            ]
            baseline_sim = round(sum(sims) / len(sims), 2) if sims else None
            weave_dev = any(f.weave_deviation_flag for f in roll_frames)
            total_latency_ms = round(sum(f.latency_ms for f in roll_frames), 1)

            roll_analysis_id = uuid.uuid4().hex
            roll_id = machine_report_service.make_roll_code(roll_analysis_id)
            warnings = _build_warnings(
                grading_preset=grading_preset,
                pixels_per_inch=roll_grading.pixels_per_inch,
                fabric_width_inches=roll_grading.fabric_width_inches,
                calibration_source=roll_grading.calibration_source,
                calibration_verified=roll_grading.calibration_verified,
                media_type="image",
                needs_review_count=roll_grading.needs_review_count,
                track_alignment_warning=roll_grading.track_alignment_warning,
                track_alignment_message=roll_grading.track_alignment_message,
                weave_deviation_flag=weave_dev,
                baseline_similarity_score=baseline_sim,
                roll_frames_count=len(roll_frames),
            )

            roll_response = RollAnalysisResponse(
                **roll_grading.model_dump(),
                roll_id=roll_id,
                machine_id=normalized_machine,
                shift=shift,
                inspected_by=inspected_by,
                analysis_id=roll_analysis_id,
                media_type="image",
                annotated_url=roll_frames[0].annotated_url,
                preprocessed_image=roll_frames[0].preprocessed_image,
                frames_processed=len(roll_frames),
                frames=roll_frames,
                frame_summaries=frame_summaries,
                detections=all_scored,
                model_sha256=frame_responses[0].model_sha256,
                counting_basis="roll image frames (4-point frame-capped)",
                warnings=warnings,
                image_width=roll_frames[0].image_width,
                image_height=roll_frames[0].image_height,
                baseline_configured=baseline_cfg,
                baseline_similarity_score=baseline_sim,
                weave_deviation_flag=weave_dev,
                latency_ms=total_latency_ms,
                user_role=user_role,
            )
            roll_dir = ARTIFACTS / roll_analysis_id
            roll_dir.mkdir(parents=True, exist_ok=True)
            (roll_dir / "response.json").write_text(
                roll_response.model_dump_json(indent=2), encoding="utf-8"
            )
            machine_report_service.record_faults_for_inspection(
                machine_id=normalized_machine,
                roll_code=roll_id,
                grade=roll_response.grade,
                track_alignment_warning=roll_response.track_alignment_warning,
                aligned_track_x=roll_response.aligned_track_x,
                aligned_defect_count=roll_response.aligned_defect_count,
                defect_counts={
                    name: entry.count
                    for name, entry in roll_response.defect_breakdown_by_class.items()
                },
                detections=roll_response.detections,
            )
            history_service.save_roll_inspection(roll_response, roll_id=roll_id)
            return roll_response
        finally:
            LOCK.release()
    finally:
        for upload in files:
            upload.file.close()

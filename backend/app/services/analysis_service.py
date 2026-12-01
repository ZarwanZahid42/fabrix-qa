"""Bounded persistent warm AI worker bridge preserving separate backend/AI venvs."""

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
from typing import TextIO

from fastapi import HTTPException, UploadFile

from app.schemas.analysis import AnalysisResponse, Detection, ScoredDetection
from app.services.grading_engine import POINTS, grade_roll

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = ROOT / "artifacts/demo"
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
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


def analyze_upload(file: UploadFile) -> AnalysisResponse:
    """Serialize requests through one warm AI worker with a bounded 15s wait."""
    extension = Path(file.filename or "").suffix.lower()
    if extension not in IMAGE_EXTENSIONS | VIDEO_EXTENSIONS:
        raise HTTPException(415, "Choose a PNG/JPEG image or MP4/AVI/MOV/WebM video")
    if not LOCK.acquire(timeout=LOCK_TIMEOUT_SECONDS):
        raise HTTPException(409, "Analysis already in progress; wait and try again")
    analysis_id = uuid.uuid4().hex
    directory = ARTIFACTS / analysis_id
    try:
        media_type = "image" if extension in IMAGE_EXTENSIONS else "video"
        directory.mkdir(parents=True)
        source = directory / ("input" + extension)
        size = 0
        with source.open("xb") as destination:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "File exceeds the 25 MiB demo limit")
                destination.write(chunk)
        if not size:
            raise HTTPException(422, "The uploaded file is empty")
        try:
            result = run_pipeline(source, directory, media_type)
            defects = [
                Detection.model_validate(value) for value in result["detections"]
            ]
            grading = grade_roll(defects)
            filename = "annotated.png" if media_type == "image" else "annotated.webm"
            if not (directory / filename).is_file():
                raise RuntimeError("Annotated output was not produced")
            response = AnalysisResponse(
                **grading.model_dump(),
                analysis_id=analysis_id,
                media_type=media_type,
                annotated_url=f"/api/results/{analysis_id}/{filename}",
                detections=[
                    ScoredDetection(
                        **d.model_dump(), penalty_points=POINTS[d.class_name]
                    )
                    for d in defects
                ],
                model_sha256=result["model_sha256"],
                frames_processed=result["frames_processed"],
                counting_basis=(
                    "image observations"
                    if media_type == "image"
                    else "frame observations (not deduplicated)"
                ),
                warnings=[
                    "PROVISIONAL demo-v1: class-based points, not a validated four-point roll grade.",
                    "No detections does not prove defect-free fabric; edge damage is a known model weakness.",
                ]
                + (
                    [
                        "Video counts repeated observations across frames; no tracking or physical roll normalization."
                    ]
                    if media_type == "video"
                    else []
                ),
            )
            (directory / "response.json").write_text(
                response.model_dump_json(indent=2), encoding="utf-8"
            )
            return response
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Internal analysis failure (request_id=%s)", analysis_id)
            raise HTTPException(
                500, f"Internal analysis error (request_id={analysis_id})"
            ) from exc
    finally:
        file.file.close()
        LOCK.release()

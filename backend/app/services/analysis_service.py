"""Bounded synchronous subprocess bridge preserving separate backend/AI venvs."""

import json
import os
import subprocess
import threading
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.schemas.analysis import AnalysisResponse, Detection, ScoredDetection
from app.services.grading_engine import POINTS, grade_roll

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = ROOT / "artifacts/demo"
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
LOCK = threading.Lock()
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".webm"}


def ai_python() -> Path:
    """Resolve the separately installed AI runtime, never install at request time."""
    default = ROOT / (
        "ai/venv/Scripts/python.exe" if os.name == "nt" else "ai/venv/bin/python"
    )
    return Path(os.environ.get("FABRIX_AI_PYTHON", str(default))).resolve()


def run_pipeline(source: Path, directory: Path, media_type: str) -> dict:
    """Run the reviewed local worker without a shell or user-controlled command."""
    interpreter = ai_python()
    if not interpreter.is_file() or not (ROOT / "ai/models/best.pt").is_file():
        raise HTTPException(
            503, "AI environment or ai/models/best.pt is missing; see docs/Demo.md"
        )
    try:
        process = subprocess.run(
            [
                str(interpreter),
                "-m",
                "ai.inference.analyze_upload",
                str(source),
                str(directory),
                media_type,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            504, "Analysis exceeded 120 seconds; try a shorter/smaller file"
        ) from exc
    if process.returncode:
        # Keep diagnostics local; never send environment paths/tracebacks to the UI.
        (directory / "error.log").write_text(process.stderr, encoding="utf-8")
        error_file = directory / "error.json"
        if error_file.is_file():
            message = json.loads(error_file.read_text(encoding="utf-8"))["detail"]
            raise HTTPException(422, message)
        raise HTTPException(
            500, "Detection failed; inspect the local analysis error.log"
        )
    return json.loads((directory / "result.json").read_text(encoding="utf-8"))


def analyze_upload(file: UploadFile) -> AnalysisResponse:
    """One request at a time; no queue, no auth, intended for loopback-only demos."""
    extension = Path(file.filename or "").suffix.lower()
    if extension not in IMAGE_EXTENSIONS | VIDEO_EXTENSIONS:
        raise HTTPException(415, "Choose a PNG/JPEG image or MP4/AVI/MOV/WebM video")
    if not LOCK.acquire(blocking=False):
        raise HTTPException(409, "Another analysis is running; wait and try again")
    try:
        media_type = "image" if extension in IMAGE_EXTENSIONS else "video"
        analysis_id = uuid.uuid4().hex
        directory = ARTIFACTS / analysis_id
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
        result = run_pipeline(source, directory, media_type)
        defects = [Detection.model_validate(value) for value in result["detections"]]
        grading = grade_roll(defects)
        filename = "annotated.png" if media_type == "image" else "annotated.webm"
        if not (directory / filename).is_file():
            raise HTTPException(500, "Annotated output was not produced")
        response = AnalysisResponse(
            **grading.model_dump(),
            analysis_id=analysis_id,
            media_type=media_type,
            annotated_url=f"/api/results/{analysis_id}/{filename}",
            detections=[
                ScoredDetection(**d.model_dump(), penalty_points=POINTS[d.class_name])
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
    finally:
        file.file.close()
        LOCK.release()

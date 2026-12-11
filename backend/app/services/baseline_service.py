"""In-memory and file-backed Golden Sample weave/texture baseline using OpenCV."""

from __future__ import annotations

import hashlib
import json
import math
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import cv2
import numpy as np
from fastapi import HTTPException, UploadFile

from app.core.config import ARTIFACTS_DIR
from app.core.security import UserRole
from app.schemas.grading import GoldenBaselineStatus

BASELINE_FILE: Path = ARTIFACTS_DIR / "golden_baseline.json"
MAX_BASELINE_BYTES: int = 25 * 1024 * 1024
MAX_IMAGE_PIXELS: int = 16_000_000
CANONICAL_SIZE: tuple[int, int] = (256, 256)
HIST_BINS: int = 32
SIMILARITY_DEVIATION_THRESHOLD: float = 75.0

_LOCK = threading.Lock()
_CACHED_PATH: Path | None = None
_CACHED_DATA: dict[str, Any] | None = None


def reset_golden_baseline_cache() -> None:
    """Clear in-memory baseline cache (used in tests when switching paths)."""
    global _CACHED_PATH, _CACHED_DATA
    with _LOCK:
        _CACHED_PATH = None
        _CACHED_DATA = None


def _compute_gray_stats(gray: np.ndarray) -> dict[str, Any]:
    """Compute normalized grayscale histogram, Laplacian variance, and edge density."""
    resized = cv2.resize(gray, CANONICAL_SIZE, interpolation=cv2.INTER_AREA)
    hist_raw = cv2.calcHist([resized], [0], None, [HIST_BINS], [0, 256]).flatten()
    hist_sum = max(float(hist_raw.sum()), 1.0)
    histogram = [round(float(v) / hist_sum, 6) for v in hist_raw]

    laplacian = cv2.Laplacian(resized, cv2.CV_64F)
    laplacian_variance = round(float(laplacian.var()), 4)

    edges = cv2.Canny(resized, 50, 150)
    edge_density = round(float(np.count_nonzero(edges)) / float(edges.size), 6)

    return {
        "grayscale_histogram": histogram,
        "laplacian_variance": laplacian_variance,
        "edge_density": edge_density,
        "mean_intensity": round(float(resized.mean()), 4),
        "std_intensity": round(float(resized.std()), 4),
    }


def extract_image_texture_stats(image_bytes: bytes) -> dict[str, Any]:
    """Decode PNG/JPEG bytes via OpenCV and extract weave/texture reference stats."""
    if not image_bytes:
        raise HTTPException(422, "Uploaded Golden Sample image is empty")
    if len(image_bytes) > MAX_BASELINE_BYTES:
        raise HTTPException(413, "Golden Sample exceeds the 25 MiB limit")

    buffer = np.frombuffer(image_bytes, dtype=np.uint8)
    bgr = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    if bgr is None or bgr.size == 0:
        raise HTTPException(
            422, "Golden Sample could not be decoded; upload a valid PNG or JPEG image"
        )

    height, width = int(bgr.shape[0]), int(bgr.shape[1])
    if width * height > MAX_IMAGE_PIXELS:
        raise HTTPException(422, "Golden Sample image exceeds 16 megapixels")

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    stats = _compute_gray_stats(gray)
    stats["width"] = width
    stats["height"] = height
    stats["image_sha256"] = hashlib.sha256(image_bytes).hexdigest()
    return stats


def _load_record_unlocked() -> dict[str, Any] | None:
    global _CACHED_PATH, _CACHED_DATA
    if _CACHED_PATH == BASELINE_FILE and _CACHED_DATA is not None:
        return _CACHED_DATA
    if not BASELINE_FILE.is_file():
        _CACHED_PATH = BASELINE_FILE
        _CACHED_DATA = None
        return None
    try:
        loaded = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        _CACHED_PATH = BASELINE_FILE
        _CACHED_DATA = None
        return None
    _CACHED_PATH = BASELINE_FILE
    _CACHED_DATA = loaded
    return loaded


def register_golden_upload(file: UploadFile, role: UserRole) -> GoldenBaselineStatus:
    """Validate, analyze, and persist a clean Grade-A Golden Sample reference image."""
    global _CACHED_PATH, _CACHED_DATA
    extension = Path(file.filename or "").suffix.lower()
    if extension not in {".png", ".jpg", ".jpeg"}:
        raise HTTPException(415, "Golden Sample baseline must be a PNG or JPEG image")
    try:
        chunks: list[bytes] = []
        total = 0
        while chunk := file.file.read(1024 * 1024):
            total += len(chunk)
            if total > MAX_BASELINE_BYTES:
                raise HTTPException(413, "Golden Sample exceeds the 25 MiB limit")
            chunks.append(chunk)
        raw_bytes = b"".join(chunks)
    finally:
        file.file.close()

    stats = extract_image_texture_stats(raw_bytes)
    record: dict[str, Any] = {
        "configured": True,
        "baseline_id": uuid.uuid4().hex,
        "filename": Path(file.filename or "golden_sample.png").name,
        "registered_at": datetime.now(UTC).isoformat(),
        "registered_by_role": role,
        **stats,
    }

    with _LOCK:
        BASELINE_FILE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE_FILE.write_text(json.dumps(record, indent=2), encoding="utf-8")
        _CACHED_PATH = BASELINE_FILE
        _CACHED_DATA = record

    return GoldenBaselineStatus(**record)


def get_golden_baseline_status() -> GoldenBaselineStatus:
    """Return current Golden Sample reference metadata, or configured=False."""
    with _LOCK:
        record = _load_record_unlocked()
    if record is None:
        return GoldenBaselineStatus(configured=False)
    return GoldenBaselineStatus(**record)


def read_media_dimensions(
    source: Path,
    media_type: Literal["image", "video"],
) -> tuple[int | None, int | None]:
    """Read pixel (width, height) from an image or video file without raising."""
    try:
        if media_type == "image":
            raw = np.fromfile(str(source), dtype=np.uint8)
            if raw.size == 0:
                return None, None
            bgr = cv2.imdecode(raw, cv2.IMREAD_COLOR)
            if bgr is None:
                return None, None
            return int(bgr.shape[1]), int(bgr.shape[0])

        cap = cv2.VideoCapture(str(source))
        try:
            if not cap.isOpened():
                return None, None
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            return (width, height) if width > 0 and height > 0 else (None, None)
        finally:
            cap.release()
    except OSError:
        return None, None


def _extract_media_gray(
    source: Path,
    media_type: Literal["image", "video"],
) -> np.ndarray | None:
    """Decode grayscale frame from an image or the first decodable frame of a video."""
    try:
        if media_type == "image":
            raw = np.fromfile(str(source), dtype=np.uint8)
            if raw.size == 0:
                return None
            bgr = cv2.imdecode(raw, cv2.IMREAD_COLOR)
            return cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) if bgr is not None else None

        cap = cv2.VideoCapture(str(source))
        try:
            if not cap.isOpened():
                return None
            ok, frame = cap.read()
            if not ok or frame is None:
                return None
            return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        finally:
            cap.release()
    except OSError:
        return None


def compute_texture_similarity(
    sample_stats: dict[str, Any],
    golden_record: dict[str, Any],
) -> tuple[float, bool]:
    """Compare sample histogram, Laplacian variance, and edge density against golden."""
    sample_hist = np.array(sample_stats["grayscale_histogram"], dtype=np.float32)
    golden_hist = np.array(golden_record["grayscale_histogram"], dtype=np.float32)

    bhat_dist = float(
        cv2.compareHist(sample_hist, golden_hist, cv2.HISTCMP_BHATTACHARYYA)
    )
    hist_sim = max(0.0, min(1.0, 1.0 - bhat_dist))

    sample_lap = float(sample_stats["laplacian_variance"])
    golden_lap = float(golden_record["laplacian_variance"])
    lap_log_diff = abs(math.log1p(sample_lap) - math.log1p(golden_lap))
    lap_sim = 1.0 / (1.0 + lap_log_diff / 2.0)

    sample_edge = float(sample_stats["edge_density"])
    golden_edge = float(golden_record["edge_density"])
    edge_diff = abs(sample_edge - golden_edge)
    edge_sim = max(0.0, 1.0 - min(1.0, edge_diff / max(golden_edge, 0.15)))

    similarity = round(
        min(
            100.0,
            max(0.0, 100.0 * (0.45 * hist_sim + 0.35 * lap_sim + 0.20 * edge_sim)),
        ),
        2,
    )
    weave_deviation = bool(
        similarity < SIMILARITY_DEVIATION_THRESHOLD
        or lap_log_diff > 1.35
        or edge_diff > 0.25
    )
    return similarity, weave_deviation


def compare_media_to_baseline(
    source: Path,
    media_type: Literal["image", "video"],
) -> tuple[bool, float | None, bool]:
    """Compare an uploaded sample against the active Golden Sample if configured."""
    with _LOCK:
        golden = _load_record_unlocked()
    if golden is None:
        return False, None, False

    gray = _extract_media_gray(source, media_type)
    if gray is None:
        return True, None, False

    sample_stats = _compute_gray_stats(gray)
    similarity, deviation = compute_texture_similarity(sample_stats, golden)
    return True, similarity, deviation

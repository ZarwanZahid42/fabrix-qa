"""Module 1 OpenCV fabric preprocessing preview (grayscale, denoise, CLAHE, ROI) and data URLs."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Literal

import cv2
import numpy as np

from app.schemas.analysis import ScoredDetection

MAX_PREVIEW_EDGE: int = 960
# Soft sage green (#3A7D63 -> BGR 99, 125, 58) and highlight (#5BA386 -> BGR 134, 163, 91)
ROI_RECT_BGR: tuple[int, int, int] = (99, 125, 58)
ROI_CORNER_BGR: tuple[int, int, int] = (134, 163, 91)
ROI_INSET_RATIO: float = 0.05


def _encode_png_data_url(image_bgr: np.ndarray) -> str | None:
    """Encode a BGR numpy image into a PNG base64 data URL."""
    ok, encoded = cv2.imencode(".png", image_bgr)
    if not ok:
        return None
    b64 = base64.b64encode(encoded.tobytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _cap_preview_dimensions(
    bgr: np.ndarray, max_edge: int = MAX_PREVIEW_EDGE
) -> tuple[np.ndarray, float]:
    """Downscale large frames proportionally so JSON base64 previews stay compact."""
    height, width = int(bgr.shape[0]), int(bgr.shape[1])
    longest = max(width, height)
    if longest <= max_edge or longest <= 0:
        return bgr, 1.0
    scale = max_edge / float(longest)
    new_w = max(1, round(width * scale))
    new_h = max(1, round(height * scale))
    return cv2.resize(bgr, (new_w, new_h), interpolation=cv2.INTER_AREA), scale


def decode_media_bgr(
    source: Path,
    media_type: Literal["image", "video"] = "image",
) -> np.ndarray | None:
    """Decode a BGR frame from an image file or the first decodable frame of a video."""
    try:
        if media_type == "image":
            raw = np.fromfile(str(source), dtype=np.uint8)
            if raw.size == 0:
                return None
            bgr = cv2.imdecode(raw, cv2.IMREAD_COLOR)
            return bgr if bgr is not None and bgr.size > 0 else None

        cap = cv2.VideoCapture(str(source))
        try:
            if not cap.isOpened():
                return None
            ok, frame = cap.read()
            if not ok or frame is None or frame.size == 0:
                return None
            return frame
        finally:
            cap.release()
    except OSError:
        return None


def generate_preprocessed_image_data_url(
    source: Path,
    media_type: Literal["image", "video"] = "image",
) -> str | None:
    """Build Module 1 grayscale + bilateral denoise + CLAHE + sage ROI preview data URL."""
    bgr = decode_media_bgr(source, media_type)
    if bgr is None:
        return None

    preview, _ = _cap_preview_dimensions(bgr)
    height, width = int(preview.shape[0]), int(preview.shape[1])
    gray = cv2.cvtColor(preview, cv2.COLOR_BGR2GRAY)

    if min(height, width) >= 5:
        denoised = cv2.bilateralFilter(gray, d=5, sigmaColor=35, sigmaSpace=35)
    elif min(height, width) >= 3:
        denoised = cv2.GaussianBlur(gray, (3, 3), 0)
    else:
        denoised = gray.copy()

    tile_w = max(1, min(8, width))
    tile_h = max(1, min(8, height))
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(tile_w, tile_h))
    enhanced = clahe.apply(denoised)

    if min(height, width) >= 9:
        soft = cv2.GaussianBlur(enhanced, (3, 3), 0)
        enhanced = cv2.addWeighted(enhanced, 1.16, soft, -0.16, 0)

    canvas = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)

    margin_x = round(width * ROI_INSET_RATIO)
    margin_y = round(height * ROI_INSET_RATIO)
    x1 = min(width - 1, max(0, margin_x))
    y1 = min(height - 1, max(0, margin_y))
    x2 = max(x1, min(width - 1, width - 1 - margin_x))
    y2 = max(y1, min(height - 1, height - 1 - margin_y))

    stroke = max(1, min(2, min(width, height) // 240))
    cv2.rectangle(canvas, (x1, y1), (x2, y2), ROI_RECT_BGR, thickness=stroke)

    if width >= 64 and height >= 64 and x2 > x1 and y2 > y1:
        tick = max(8, min(width, height) // 14)
        tick_stroke = stroke + 1
        for cx, cy, dx, dy in (
            (x1, y1, 1, 1),
            (x2, y1, -1, 1),
            (x1, y2, 1, -1),
            (x2, y2, -1, -1),
        ):
            cv2.line(
                canvas,
                (cx, cy),
                (cx + dx * tick, cy),
                ROI_CORNER_BGR,
                thickness=tick_stroke,
            )
            cv2.line(
                canvas,
                (cx, cy),
                (cx, cy + dy * tick),
                ROI_CORNER_BGR,
                thickness=tick_stroke,
            )

    if width >= 180 and height >= 100:
        label_pos = (x1 + 8, max(16, y1 + 18))
        cv2.putText(
            canvas,
            "ROI ACTIVE",
            label_pos,
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            ROI_CORNER_BGR,
            1,
            cv2.LINE_AA,
        )

    return _encode_png_data_url(canvas)


def encode_original_image_data_url(
    source: Path,
    media_type: Literal["image", "video"] = "image",
) -> str | None:
    """Encode a bounded-resolution original frame data URL without exposing raw upload paths."""
    bgr = decode_media_bgr(source, media_type)
    if bgr is None:
        return None
    preview, _ = _cap_preview_dimensions(bgr)
    return _encode_png_data_url(preview)


def generate_heatmap_image_data_url(
    source: Path,
    detections: list[ScoredDetection],
    media_type: Literal["image", "video"] = "image",
) -> str | None:
    """Generate a visual defect-density thermal overlay data URL for per-frame roll results."""
    bgr = decode_media_bgr(source, media_type)
    if bgr is None:
        return None

    preview, scale = _cap_preview_dimensions(bgr)
    height, width = int(preview.shape[0]), int(preview.shape[1])
    if not detections or width < 4 or height < 4:
        return _encode_png_data_url(preview)

    density = np.zeros((height, width), dtype=np.float32)
    for det in detections:
        x1, y1, x2, y2 = (coord * scale for coord in det.xyxy)
        cx = round(min(width - 1, max(0.0, (x1 + x2) / 2.0)))
        cy = round(min(height - 1, max(0.0, (y1 + y2) / 2.0)))
        rx = max(6, round(max(4.0, (x2 - x1) * 0.75)))
        ry = max(6, round(max(4.0, (y2 - y1) * 0.75)))
        weight = min(1.0, 0.45 + 0.14 * float(det.penalty_points))
        stamp = np.zeros_like(density)
        cv2.ellipse(stamp, (cx, cy), (rx, ry), 0.0, 0.0, 360.0, weight, -1)
        density = np.maximum(density, stamp)

    ksize = max(5, (min(width, height) // 7) | 1)
    blurred = cv2.GaussianBlur(density, (ksize, ksize), 0)
    peak = float(blurred.max())
    if peak <= 1e-6:
        return _encode_png_data_url(preview)

    norm_u8 = np.clip((blurred / peak) * 255.0, 0, 255).astype(np.uint8)
    colored = cv2.applyColorMap(norm_u8, cv2.COLORMAP_JET)
    alpha = (blurred / peak)[..., None] * 0.52
    blended = np.clip(
        preview.astype(np.float32) * (1.0 - alpha) + colored.astype(np.float32) * alpha,
        0,
        255,
    ).astype(np.uint8)
    return _encode_png_data_url(blended)


def read_media_dimensions(
    source: Path, media_type: Literal["image", "video"]
) -> tuple[int | None, int | None]:
    """Read (width, height) from an image or first video frame without failing the request."""
    bgr = decode_media_bgr(source, media_type)
    if bgr is None:
        return None, None
    return int(bgr.shape[1]), int(bgr.shape[0])

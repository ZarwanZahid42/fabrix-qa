"""ASTM D5430-13 4-Point Digital Grading & Quality Analytics Engine."""

from __future__ import annotations

import threading
from datetime import UTC, datetime
from typing import Literal

from app.core.config import (
    DEFAULT_FABRIC_WIDTH_INCHES,
    DEFAULT_FRAME_HEIGHT_PX,
    DEFAULT_FRAME_WIDTH_PX,
    DEFAULT_PIXELS_PER_INCH,
    DEFAULT_PRESET_THRESHOLDS,
    LINEAR_YARD_INCHES,
    LOW_CONFIDENCE_REASON,
    LOW_CONFIDENCE_REVIEW_CEILING,
    MAX_POINTS_PER_FRAME,
    TRACK_ALIGNMENT_MESSAGE,
    TRACK_ALIGNMENT_TOLERANCE,
)
from app.schemas.analysis import (
    ClassBreakdown,
    Detection,
    FrameGradeSummary,
    GradeLetter,
    GradingPreset,
    GradingResult,
    ScoredDetection,
)
from app.schemas.grading import (
    PresetThresholds,
    ThresholdConfigResponse,
    ThresholdOverrideRequest,
)

HOLE_CLASSES: frozenset[str] = frozenset({"hole"})
SIZE_EPSILON: float = 1e-9

_CONFIG_LOCK = threading.Lock()
_ACTIVE_THRESHOLDS: dict[GradingPreset, tuple[float, float]] = {
    "standard": DEFAULT_PRESET_THRESHOLDS["standard"],
    "export_strict": DEFAULT_PRESET_THRESHOLDS["export_strict"],
}
_CALIBRATION_DEFAULTS: dict[str, object] = {
    "pixels_per_inch": DEFAULT_PIXELS_PER_INCH,
    "fabric_width_inches": DEFAULT_FABRIC_WIDTH_INCHES,
    "calibration_source": "assumed_demo",
    "calibration_verified": False,
}
_CONFIG_AUDIT: dict[str, str | None] = {
    "updated_by_role": None,
    "updated_at": None,
}


def reset_threshold_configuration() -> None:
    """Restore default ASTM preset cutoffs and calibration values (used in tests)."""
    with _CONFIG_LOCK:
        _ACTIVE_THRESHOLDS["standard"] = DEFAULT_PRESET_THRESHOLDS["standard"]
        _ACTIVE_THRESHOLDS["export_strict"] = DEFAULT_PRESET_THRESHOLDS["export_strict"]
        _CALIBRATION_DEFAULTS["pixels_per_inch"] = DEFAULT_PIXELS_PER_INCH
        _CALIBRATION_DEFAULTS["fabric_width_inches"] = DEFAULT_FABRIC_WIDTH_INCHES
        _CALIBRATION_DEFAULTS["calibration_source"] = "assumed_demo"
        _CALIBRATION_DEFAULTS["calibration_verified"] = False
        _CONFIG_AUDIT["updated_by_role"] = None
        _CONFIG_AUDIT["updated_at"] = None


def get_threshold_configuration() -> ThresholdConfigResponse:
    """Return active preset thresholds and calibration defaults."""
    with _CONFIG_LOCK:
        presets = {
            preset: PresetThresholds(grade_a_max=limits[0], grade_b_max=limits[1])
            for preset, limits in _ACTIVE_THRESHOLDS.items()
        }
        return ThresholdConfigResponse(
            presets=presets,
            default_pixels_per_inch=float(_CALIBRATION_DEFAULTS["pixels_per_inch"]),  # type: ignore[arg-type]
            default_fabric_width_inches=float(_CALIBRATION_DEFAULTS["fabric_width_inches"]),  # type: ignore[arg-type]
            calibration_source=_CALIBRATION_DEFAULTS["calibration_source"],  # type: ignore[arg-type]
            calibration_verified=bool(_CALIBRATION_DEFAULTS["calibration_verified"]),
            updated_by_role=_CONFIG_AUDIT["updated_by_role"],
            updated_at=_CONFIG_AUDIT["updated_at"],
        )


def update_threshold_configuration(
    override: ThresholdOverrideRequest,
    role: str,
) -> ThresholdConfigResponse:
    """Apply manager-authorized strictness threshold or calibration overrides."""
    with _CONFIG_LOCK:
        _ACTIVE_THRESHOLDS[override.preset] = (
            float(override.grade_a_max),
            float(override.grade_b_max),
        )
        if (
            override.reference_pixels is not None
            and override.reference_inches is not None
        ):
            _CALIBRATION_DEFAULTS["pixels_per_inch"] = round(
                float(override.reference_pixels) / float(override.reference_inches), 4
            )
            _CALIBRATION_DEFAULTS["calibration_source"] = "ruler_calibrated"
            _CALIBRATION_DEFAULTS["calibration_verified"] = True
        elif override.pixels_per_inch is not None:
            _CALIBRATION_DEFAULTS["pixels_per_inch"] = float(override.pixels_per_inch)
            _CALIBRATION_DEFAULTS["calibration_source"] = "manual_override"
            _CALIBRATION_DEFAULTS["calibration_verified"] = False
        if override.fabric_width_inches is not None:
            _CALIBRATION_DEFAULTS["fabric_width_inches"] = float(
                override.fabric_width_inches
            )
        _CONFIG_AUDIT["updated_by_role"] = role
        _CONFIG_AUDIT["updated_at"] = datetime.now(UTC).isoformat()
    return get_threshold_configuration()


def get_calibration_defaults() -> tuple[float, float]:
    """Return current default (pixels_per_inch, fabric_width_inches)."""
    with _CONFIG_LOCK:
        return (
            float(_CALIBRATION_DEFAULTS["pixels_per_inch"]),  # type: ignore[arg-type]
            float(_CALIBRATION_DEFAULTS["fabric_width_inches"]),  # type: ignore[arg-type]
        )


def get_calibration_metadata() -> (
    tuple[Literal["assumed_demo", "manual_override", "ruler_calibrated"], bool]
):
    """Return current (calibration_source, calibration_verified) metadata."""
    with _CONFIG_LOCK:
        return (
            _CALIBRATION_DEFAULTS["calibration_source"],  # type: ignore[return-value]
            bool(_CALIBRATION_DEFAULTS["calibration_verified"]),
        )


def assign_astm_defect_points(class_name: str, max_dimension_inches: float) -> int:
    """Assign 1-4 penalty points per ASTM D5430-13 size bands and hole rule."""
    if class_name in HOLE_CLASSES:
        return 2 if max_dimension_inches <= 1.0 + SIZE_EPSILON else 4
    if max_dimension_inches <= 3.0 + SIZE_EPSILON:
        return 1
    if max_dimension_inches <= 6.0 + SIZE_EPSILON:
        return 2
    if max_dimension_inches <= 9.0 + SIZE_EPSILON:
        return 3
    return 4


def evaluate_confidence_review(confidence: float) -> tuple[bool, str | None]:
    """Flag low-confidence detections (< 0.45) for operator verification."""
    if confidence < LOW_CONFIDENCE_REVIEW_CEILING:
        return True, LOW_CONFIDENCE_REASON
    return False, None


def score_single_detection(
    detection: Detection,
    *,
    pixels_per_inch: float,
    reference_width_px: float,
    reference_height_px: float,
) -> ScoredDetection:
    """Convert a raw pixel box into physical inches, ASTM points, and review metadata."""
    x1, y1, x2, y2 = detection.xyxy
    width_in = (x2 - x1) / pixels_per_inch
    height_in = (y2 - y1) / pixels_per_inch
    max_dim_in = max(width_in, height_in)
    points = assign_astm_defect_points(detection.class_name, max_dim_in)
    needs_review, review_reason = evaluate_confidence_review(detection.confidence)

    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0
    norm_x = min(1.0, max(0.0, cx / max(1.0, reference_width_px)))
    norm_y = min(1.0, max(0.0, cy / max(1.0, reference_height_px)))

    return ScoredDetection(
        **detection.model_dump(),
        penalty_points=points,
        width_inches=round(width_in, 4),
        height_inches=round(height_in, 4),
        max_dimension_inches=round(max_dim_in, 4),
        normalized_x_center=round(norm_x, 4),
        normalized_y_center=round(norm_y, 4),
        needs_review=needs_review,
        review_reason=review_reason,
    )


def detect_track_alignment(
    scored_detections: list[ScoredDetection],
    tolerance: float = TRACK_ALIGNMENT_TOLERANCE,
) -> tuple[bool, str | None, float | None, int]:
    """Check if >= 2 active defects align along a vertical X-track within +/-5%."""
    if len(scored_detections) < 2:
        return False, None, None, 0

    xs = [d.normalized_x_center for d in scored_detections]
    best_cluster: list[float] = []
    limit = tolerance + 1e-9

    for anchor in xs:
        cluster = [x for x in xs if abs(x - anchor) <= limit]
        if len(cluster) >= 2 and len(cluster) > len(best_cluster):
            best_cluster = cluster

    if not best_cluster:
        return False, None, None, 0

    mean_x = round(sum(best_cluster) / len(best_cluster), 4)
    return True, TRACK_ALIGNMENT_MESSAGE, mean_x, len(best_cluster)


def compute_clean_yield_percent(
    active_detections: list[ScoredDetection],
    *,
    frames_processed: int,
    media_type: Literal["image", "video"],
    frame_dimensions: list[tuple[int | None, int | None]] | None = None,
    reference_width_px: float = float(DEFAULT_FRAME_WIDTH_PX),
    reference_height_px: float = float(DEFAULT_FRAME_HEIGHT_PX),
) -> float:
    """Compute area-based Clean Yield % = ((Inspected Area - Defective Area) / Inspected Area) * 100."""
    _ = media_type  # Area-based yield applies uniformly to images, roll batches, and videos
    safe_frames = max(1, frames_processed)
    frame_areas_px: list[float] = []
    for frame_idx in range(safe_frames):
        fw_px, fh_px = _resolve_frame_px(
            frame_idx, frame_dimensions, reference_width_px, reference_height_px
        )
        frame_areas_px.append(max(1.0, fw_px * fh_px))

    defective_area_by_frame: dict[int, float] = {}
    for det in active_detections:
        frame_key = det.frame_index if det.frame_index is not None else 0
        if not 0 <= frame_key < safe_frames:
            frame_key = 0
        x1, y1, x2, y2 = det.xyxy
        box_area = max(0.0, (x2 - x1) * (y2 - y1))
        defective_area_by_frame[frame_key] = (
            defective_area_by_frame.get(frame_key, 0.0) + box_area
        )

    total_inspected_px = sum(frame_areas_px)
    total_defective_px = sum(
        min(frame_areas_px[idx], defective_area_by_frame.get(idx, 0.0))
        for idx in range(safe_frames)
    )
    clean_ratio = max(
        0.0, min(1.0, (total_inspected_px - total_defective_px) / total_inspected_px)
    )
    return round(clean_ratio * 100.0, 2)


def map_astm_grade(
    points_per_100_sq_yds: float,
    *,
    grading_preset: GradingPreset = "standard",
    custom_grade_a_max: float | None = None,
    custom_grade_b_max: float | None = None,
) -> GradeLetter:
    """Map normalized ASTM points/100 sq yds to Grade A, B, or C under buyer preset."""
    if custom_grade_a_max is not None and custom_grade_b_max is not None:
        a_max, b_max = custom_grade_a_max, custom_grade_b_max
    else:
        with _CONFIG_LOCK:
            a_max, b_max = _ACTIVE_THRESHOLDS[grading_preset]

    if points_per_100_sq_yds <= a_max + SIZE_EPSILON:
        return "A"
    if points_per_100_sq_yds <= b_max + SIZE_EPSILON:
        return "B"
    return "C"


def _resolve_frame_px(
    frame_index: int,
    frame_dimensions: list[tuple[int | None, int | None]] | None,
    fallback_width_px: float,
    fallback_height_px: float,
) -> tuple[float, float]:
    """Resolve pixel reference (width, height) for a specific frame index."""
    if frame_dimensions and 0 <= frame_index < len(frame_dimensions):
        fw, fh = frame_dimensions[frame_index]
        resolved_w = float(fw) if fw is not None and fw >= 32 else fallback_width_px
        resolved_h = float(fh) if fh is not None and fh >= 32 else fallback_height_px
        return resolved_w, resolved_h
    return fallback_width_px, fallback_height_px


def evaluate_roll_inspection(
    defects: list[Detection | dict],
    *,
    dismissed_indices: set[int] | None = None,
    grading_preset: GradingPreset = "standard",
    pixels_per_inch: float | None = None,
    fabric_width_inches: float | None = None,
    inspected_length_inches: float | None = None,
    image_width: int | None = None,
    image_height: int | None = None,
    frames_processed: int = 1,
    frame_dimensions: list[tuple[int | None, int | None]] | None = None,
    media_type: Literal["image", "video"] = "image",
    frame_step_inches: float | None = None,
    custom_grade_a_max: float | None = None,
    custom_grade_b_max: float | None = None,
) -> tuple[
    GradingResult,
    list[ScoredDetection],
    list[ScoredDetection],
    list[FrameGradeSummary],
]:
    """Run full ASTM D5430-13 scoring, per-frame 4-pt cap, roll aggregation, and alignment."""
    default_ppi, default_width_in = get_calibration_defaults()
    resolved_ppi = float(
        pixels_per_inch if pixels_per_inch is not None else default_ppi
    )
    resolved_width_in = float(
        fabric_width_inches if fabric_width_inches is not None else default_width_in
    )
    if resolved_ppi <= 0 or resolved_width_in <= 0:
        raise ValueError("pixels_per_inch and fabric_width_inches must be positive")

    validated: list[Detection] = [
        item if isinstance(item, Detection) else Detection.model_validate(item)
        for item in defects
    ]

    max_x2 = max((d.xyxy[2] for d in validated), default=0.0)
    max_y2 = max((d.xyxy[3] for d in validated), default=0.0)
    ref_width_px = (
        float(image_width)
        if image_width is not None and image_width >= 32
        else max(float(DEFAULT_FRAME_WIDTH_PX), max_x2)
    )
    ref_height_px = (
        float(image_height)
        if image_height is not None and image_height >= 32
        else max(float(DEFAULT_FRAME_HEIGHT_PX), max_y2)
    )

    dismissed_set = dismissed_indices or set()
    active_scored: list[ScoredDetection] = []
    dismissed_scored: list[ScoredDetection] = []

    for index, raw_det in enumerate(validated):
        det_frame_idx = raw_det.frame_index if raw_det.frame_index is not None else 0
        det_ref_w, det_ref_h = _resolve_frame_px(
            det_frame_idx, frame_dimensions, ref_width_px, ref_height_px
        )
        scored = score_single_detection(
            raw_det,
            pixels_per_inch=resolved_ppi,
            reference_width_px=det_ref_w,
            reference_height_px=det_ref_h,
        )
        if index in dismissed_set:
            dismissed_scored.append(scored)
        else:
            active_scored.append(scored)

    breakdown: dict[str, ClassBreakdown] = {}
    segment_points: dict[int, int] = {}
    raw_frame_points: dict[int, int] = {}
    frame_defect_counts: dict[int, int] = {}

    for scored in active_scored:
        entry = breakdown.setdefault(
            scored.class_name, ClassBreakdown(count=0, points=0)
        )
        entry.count += 1
        entry.points += scored.penalty_points

        frame_key = scored.frame_index if scored.frame_index is not None else 0
        raw_frame_points[frame_key] = (
            raw_frame_points.get(frame_key, 0) + scored.penalty_points
        )
        frame_defect_counts[frame_key] = frame_defect_counts.get(frame_key, 0) + 1

        if frame_step_inches is not None and frame_step_inches > 0:
            segment_key = int((frame_key * frame_step_inches) // LINEAR_YARD_INCHES)
        else:
            segment_key = frame_key
        segment_points[segment_key] = (
            segment_points.get(segment_key, 0) + scored.penalty_points
        )

    raw_total_points = sum(entry.points for entry in breakdown.values())
    capped_penalty_points = sum(
        min(MAX_POINTS_PER_FRAME, pts) for pts in segment_points.values()
    )

    safe_frames = max(
        1,
        frames_processed,
        len(frame_dimensions) if frame_dimensions else 0,
        max(
            (d.frame_index + 1 for d in validated if d.frame_index is not None),
            default=1,
        ),
    )

    per_frame_lengths_in: list[float] = []
    for frame_idx in range(safe_frames):
        _, fh_px = _resolve_frame_px(
            frame_idx, frame_dimensions, ref_width_px, ref_height_px
        )
        per_frame_lengths_in.append(fh_px / resolved_ppi)

    if inspected_length_inches is not None:
        resolved_length_in = float(inspected_length_inches)
    else:
        resolved_length_in = sum(per_frame_lengths_in)

    # When explicit total length is supplied without per-frame dimensions, distribute evenly.
    if inspected_length_inches is not None and not frame_dimensions:
        even_frame_len = resolved_length_in / float(safe_frames)
        per_frame_lengths_in = [even_frame_len] * safe_frames

    frame_summaries: list[FrameGradeSummary] = []
    for frame_idx in range(safe_frames):
        raw_pts = raw_frame_points.get(frame_idx, 0)
        capped_pts = min(MAX_POINTS_PER_FRAME, raw_pts)
        frame_len_in = max(1e-6, per_frame_lengths_in[frame_idx])
        frame_norm = round(
            (capped_pts * 3600.0) / (frame_len_in * resolved_width_in),
            2,
        )
        frame_grade = map_astm_grade(
            frame_norm,
            grading_preset=grading_preset,
            custom_grade_a_max=custom_grade_a_max,
            custom_grade_b_max=custom_grade_b_max,
        )
        frame_summaries.append(
            FrameGradeSummary(
                frame_index=frame_idx,
                frame_points=capped_pts,
                raw_frame_points=raw_pts,
                points_per_100_sq_yds=frame_norm,
                frame_grade=frame_grade,
                defect_count=frame_defect_counts.get(frame_idx, 0),
            )
        )

    points_per_100_sq_yds = round(
        (capped_penalty_points * 3600.0) / (resolved_length_in * resolved_width_in),
        2,
    )
    grade = map_astm_grade(
        points_per_100_sq_yds,
        grading_preset=grading_preset,
        custom_grade_a_max=custom_grade_a_max,
        custom_grade_b_max=custom_grade_b_max,
    )
    clean_frames_count = sum(1 for fs in frame_summaries if fs.defect_count == 0)
    clean_yield = compute_clean_yield_percent(
        active_scored,
        frames_processed=safe_frames,
        media_type=media_type,
        frame_dimensions=frame_dimensions,
        reference_width_px=ref_width_px,
        reference_height_px=ref_height_px,
    )
    cal_source, cal_verified = get_calibration_metadata()
    if pixels_per_inch is not None and cal_source == "assumed_demo":
        cal_source = "manual_override"
        cal_verified = False
    align_warn, align_msg, align_x, align_count = detect_track_alignment(active_scored)
    needs_review_count = sum(1 for d in active_scored if d.needs_review)

    summary = GradingResult(
        total_points=capped_penalty_points,
        raw_total_points=raw_total_points,
        capped_penalty_points=capped_penalty_points,
        total_roll_penalty_points=capped_penalty_points,
        points_per_100_sq_yds=points_per_100_sq_yds,
        grade=grade,
        approval_status="approved" if grade == "A" else "pending",
        grading_preset=grading_preset,
        pixels_per_inch=round(resolved_ppi, 4),
        fabric_width_inches=round(resolved_width_in, 4),
        inspected_length_inches=round(resolved_length_in, 4),
        calibration_source=cal_source,
        calibration_verified=cal_verified,
        defect_count=len(active_scored),
        needs_review_count=needs_review_count,
        clean_yield_percent=clean_yield,
        clean_frames_count=clean_frames_count,
        total_frames=safe_frames,
        track_alignment_warning=align_warn,
        track_alignment_message=align_msg,
        aligned_track_x=align_x,
        aligned_defect_count=align_count,
        defect_breakdown_by_class=breakdown,
    )
    return summary, active_scored, dismissed_scored, frame_summaries


def evaluate_inspection(
    defects: list[Detection | dict],
    *,
    dismissed_indices: set[int] | None = None,
    grading_preset: GradingPreset = "standard",
    pixels_per_inch: float | None = None,
    fabric_width_inches: float | None = None,
    inspected_length_inches: float | None = None,
    image_width: int | None = None,
    image_height: int | None = None,
    frames_processed: int = 1,
    frame_dimensions: list[tuple[int | None, int | None]] | None = None,
    media_type: Literal["image", "video"] = "image",
    frame_step_inches: float | None = None,
    custom_grade_a_max: float | None = None,
    custom_grade_b_max: float | None = None,
) -> tuple[GradingResult, list[ScoredDetection], list[ScoredDetection]]:
    """Run full ASTM D5430-13 scoring, frame/yard 4-pt cap, yield, and alignment checks."""
    summary, active_scored, dismissed_scored, _ = evaluate_roll_inspection(
        defects,
        dismissed_indices=dismissed_indices,
        grading_preset=grading_preset,
        pixels_per_inch=pixels_per_inch,
        fabric_width_inches=fabric_width_inches,
        inspected_length_inches=inspected_length_inches,
        image_width=image_width,
        image_height=image_height,
        frames_processed=frames_processed,
        frame_dimensions=frame_dimensions,
        media_type=media_type,
        frame_step_inches=frame_step_inches,
        custom_grade_a_max=custom_grade_a_max,
        custom_grade_b_max=custom_grade_b_max,
    )
    return summary, active_scored, dismissed_scored


def grade_roll(
    defects: list[Detection | dict],
    *,
    grading_preset: GradingPreset = "standard",
    pixels_per_inch: float | None = None,
    fabric_width_inches: float | None = None,
    inspected_length_inches: float | None = None,
    image_width: int | None = None,
    image_height: int | None = None,
    frames_processed: int = 1,
    media_type: Literal["image", "video"] = "image",
) -> GradingResult:
    """Convenience entry point returning ASTM GradingResult for a list of detections."""
    result, _, _ = evaluate_inspection(
        defects,
        grading_preset=grading_preset,
        pixels_per_inch=pixels_per_inch,
        fabric_width_inches=fabric_width_inches,
        inspected_length_inches=inspected_length_inches,
        image_width=image_width,
        image_height=image_height,
        frames_processed=frames_processed,
        media_type=media_type,
    )
    return result

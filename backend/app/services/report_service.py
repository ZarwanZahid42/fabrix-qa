"""Roll Quality Certificate compilation and Grade-C escalation acknowledgement store."""

from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import HTTPException

from app.core.security import UserRole
from app.schemas.alert import (
    EscalationAcknowledgeRequest,
    EscalationAcknowledgeResponse,
)
from app.schemas.analysis import Detection, ScoredDetection
from app.schemas.grading import (
    AlignmentReport,
    BaselineComparisonReport,
    CertificateDefectRecord,
    CertificateRequest,
    RollQualityCertificate,
    SignOffMetadata,
    SpatialCoordinate,
)
from app.services import analysis_service, baseline_service
from app.services.grading_engine import evaluate_roll_inspection

_ESCALATION_LOCK = threading.Lock()
_ESCALATIONS: list[EscalationAcknowledgeResponse] = []


def reset_escalations() -> None:
    """Clear in-memory escalation audit log (used in tests)."""
    with _ESCALATION_LOCK:
        _ESCALATIONS.clear()


def acknowledge_escalation(
    payload: EscalationAcknowledgeRequest,
    role: Literal["manager"] = "manager",
) -> EscalationAcknowledgeResponse:
    """Record a manager-authorized Grade-C escalation acknowledgement."""
    entry = EscalationAcknowledgeResponse(
        escalation_id=uuid.uuid4().hex,
        analysis_id=payload.analysis_id,
        roll_id=payload.roll_id,
        grade=payload.grade,
        points_per_100_sq_yds=payload.points_per_100_sq_yds,
        acknowledged_by_role=role,
        manager_name=payload.manager_name,
        action_taken=payload.action_taken
        or "Grade-C escalation reviewed and acknowledged",
        acknowledged_at=datetime.now(UTC).isoformat(),
    )
    with _ESCALATION_LOCK:
        _ESCALATIONS.append(entry)
    return entry


def list_escalations() -> list[EscalationAcknowledgeResponse]:
    """Return recorded Grade-C escalation acknowledgements."""
    with _ESCALATION_LOCK:
        return list(_ESCALATIONS)


def _to_certificate_defect(
    index: int,
    scored: ScoredDetection,
    *,
    dismissed: bool,
) -> CertificateDefectRecord:
    x1, y1, x2, y2 = scored.xyxy
    return CertificateDefectRecord(
        observation_index=index,
        class_name=scored.class_name,
        confidence=scored.confidence,
        xyxy=scored.xyxy,
        width_inches=scored.width_inches,
        height_inches=scored.height_inches,
        max_dimension_inches=scored.max_dimension_inches,
        penalty_points=scored.penalty_points,
        needs_review=scored.needs_review,
        review_reason=scored.review_reason,
        spatial_coordinates=SpatialCoordinate(
            x_center_px=round((x1 + x2) / 2.0, 2),
            y_center_px=round((y1 + y2) / 2.0, 2),
            normalized_x=scored.normalized_x_center,
            normalized_y=scored.normalized_y_center,
        ),
        frame_index=scored.frame_index,
        time_seconds=scored.time_seconds,
        dismissed=dismissed,
    )


def _load_saved_analysis(analysis_id: str, artifacts_root: Path) -> dict:
    if not re.fullmatch(r"[0-9a-f]{32}", analysis_id):
        raise HTTPException(404, "Referenced analysis_id was not found")
    response_file = artifacts_root / analysis_id / "response.json"
    if not response_file.is_file():
        raise HTTPException(404, "Referenced analysis_id was not found")
    return json.loads(response_file.read_text(encoding="utf-8"))


def compile_roll_certificate(
    request: CertificateRequest,
    role: UserRole,
) -> RollQualityCertificate:
    """Compile an auditable ASTM D5430-13 Roll Quality Certificate JSON payload."""
    if request.manager_signoff and role != "manager":
        raise HTTPException(
            403,
            "Forbidden: manager role required ('X-User-Role: manager') to issue a manager-approved Roll Quality Certificate.",
        )

    saved: dict | None = None
    if request.detections is None:
        if not request.analysis_id:
            raise HTTPException(
                422,
                "Provide either analysis_id or detections to compile a Roll Quality Certificate.",
            )
        saved = _load_saved_analysis(request.analysis_id, analysis_service.ARTIFACTS)
        raw_detections = [Detection.model_validate(d) for d in saved["detections"]]
    else:
        raw_detections = request.detections
        if request.analysis_id and re.fullmatch(r"[0-9a-f]{32}", request.analysis_id):
            candidate = (
                analysis_service.ARTIFACTS / request.analysis_id / "response.json"
            )
            if candidate.is_file():
                saved = json.loads(candidate.read_text(encoding="utf-8"))

    media_type: Literal["image", "video"] = (
        request.media_type or (saved.get("media_type") if saved else None) or "image"
    )
    frames_processed = int(
        request.frames_processed
        or (saved.get("frames_processed") if saved else None)
        or 1
    )
    image_width = request.image_width or (saved.get("image_width") if saved else None)
    image_height = request.image_height or (
        saved.get("image_height") if saved else None
    )

    saved_frame_dims: list[tuple[int | None, int | None]] | None = None
    if saved and isinstance(saved.get("frames"), list):
        saved_frame_dims = [
            (f.get("image_width"), f.get("image_height")) for f in saved["frames"]
        ]
    frame_dimensions = request.frame_dimensions or saved_frame_dims
    inspected_length_inches = request.inspected_length_inches or (
        saved.get("inspected_length_inches") if saved and not frame_dimensions else None
    )

    dismissed_set = set(request.dismissed_indices)
    grading, _, _, frame_summaries = evaluate_roll_inspection(
        raw_detections,
        dismissed_indices=dismissed_set,
        grading_preset=request.grading_preset,
        pixels_per_inch=request.pixels_per_inch,
        fabric_width_inches=request.fabric_width_inches,
        inspected_length_inches=inspected_length_inches,
        image_width=image_width,
        image_height=image_height,
        frames_processed=frames_processed,
        frame_dimensions=frame_dimensions,
        media_type=media_type,
    )

    # Score all detections preserving their original observation index
    _, all_scored_preserve_idx, _, _ = evaluate_roll_inspection(
        raw_detections,
        dismissed_indices=set(),
        grading_preset=request.grading_preset,
        pixels_per_inch=request.pixels_per_inch,
        fabric_width_inches=request.fabric_width_inches,
        inspected_length_inches=inspected_length_inches,
        image_width=image_width,
        image_height=image_height,
        frames_processed=frames_processed,
        frame_dimensions=frame_dimensions,
        media_type=media_type,
    )
    active_records: list[CertificateDefectRecord] = []
    dismissed_records: list[CertificateDefectRecord] = []
    for idx, scored in enumerate(all_scored_preserve_idx):
        is_dismissed = idx in dismissed_set
        rec = _to_certificate_defect(idx, scored, dismissed=is_dismissed)
        if is_dismissed:
            dismissed_records.append(rec)
        else:
            active_records.append(rec)

    baseline_status = baseline_service.get_golden_baseline_status()
    baseline_score = (
        request.baseline_similarity_score
        if request.baseline_similarity_score is not None
        else (saved.get("baseline_similarity_score") if saved else None)
    )
    weave_dev = (
        request.weave_deviation_flag
        if request.weave_deviation_flag is not None
        else bool(saved.get("weave_deviation_flag", False) if saved else False)
    )
    baseline_configured = bool(
        baseline_status.configured
        or baseline_score is not None
        or (saved.get("baseline_configured", False) if saved else False)
    )

    issued_at = datetime.now(UTC).isoformat()
    cert_id = uuid.uuid4().hex
    roll_id = (
        request.roll_id
        or (saved.get("roll_id") if saved else None)
        or f"ROLL-{cert_id[:8].upper()}"
    )

    return RollQualityCertificate(
        certificate_id=cert_id,
        roll_id=roll_id,
        analysis_id=request.analysis_id,
        issued_at=issued_at,
        grading_preset=request.grading_preset,
        calibration={
            "pixels_per_inch": grading.pixels_per_inch,
            "fabric_width_inches": grading.fabric_width_inches,
            "inspected_length_inches": grading.inspected_length_inches,
        },
        points_per_100_sq_yds=grading.points_per_100_sq_yds,
        total_roll_penalty_points=grading.total_roll_penalty_points,
        capped_penalty_points=grading.capped_penalty_points,
        raw_penalty_points=grading.raw_total_points,
        final_grade=grading.grade,
        clean_yield_percent=grading.clean_yield_percent,
        clean_frames_count=grading.clean_frames_count,
        total_frames=grading.total_frames,
        frame_summaries=frame_summaries,
        defect_counts={
            "active": len(active_records),
            "dismissed_false_positives": len(dismissed_records),
            "needs_review": grading.needs_review_count,
        },
        active_defects=active_records,
        dismissed_false_positives=dismissed_records,
        alignment_warning=AlignmentReport(
            track_alignment_warning=grading.track_alignment_warning,
            message=grading.track_alignment_message,
            aligned_track_x=grading.aligned_track_x,
            aligned_defect_count=grading.aligned_defect_count,
        ),
        baseline_comparison=BaselineComparisonReport(
            baseline_configured=baseline_configured,
            baseline_similarity_score=baseline_score,
            weave_deviation_flag=weave_dev,
        ),
        sign_off=SignOffMetadata(
            submitted_by_role=role,
            operator_name=request.operator_name,
            manager_name=request.manager_name if role == "manager" else None,
            operator_verified=request.operator_verified,
            manager_approved=bool(role == "manager" and request.manager_signoff),
            signed_off_at=issued_at,
            notes=request.notes,
        ),
    )

"""ASTM D5430-13 live recalculation and strictness threshold routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.security import AuthenticatedPrincipal, require_manager
from app.schemas.analysis import GradingPreset
from app.schemas.grading import (
    RecalculateGradeRequest,
    RecalculateGradeResponse,
    ThresholdConfigResponse,
    ThresholdOverrideRequest,
)
from app.services import history_service
from app.services.grading_engine import (
    evaluate_roll_inspection,
    get_threshold_configuration,
    update_threshold_configuration,
)

router = APIRouter(tags=["grading"])


@router.post("/recalculate-grade", response_model=RecalculateGradeResponse)
def recalculate_grade(
    payload: RecalculateGradeRequest,
    _principal: Annotated[AuthenticatedPrincipal, Depends(require_manager)],
    grading_preset: Annotated[GradingPreset | None, Query()] = None,
) -> RecalculateGradeResponse:
    """Recalculate ASTM 4-point score and grade after false-positive review."""
    if (payload.custom_grade_a_max is None) != (payload.custom_grade_b_max is None):
        raise HTTPException(
            422,
            "Provide both custom_grade_a_max and custom_grade_b_max when overriding thresholds.",
        )
    if (
        payload.custom_grade_a_max is not None
        and payload.custom_grade_b_max is not None
        and payload.custom_grade_b_max <= payload.custom_grade_a_max
    ):
        raise HTTPException(
            422, "custom_grade_b_max must be strictly greater than custom_grade_a_max."
        )

    effective_preset = grading_preset or payload.grading_preset
    summary, active_scored, dismissed_scored, frame_summaries = (
        evaluate_roll_inspection(
            payload.detections,
            dismissed_indices=set(payload.dismissed_indices),
            grading_preset=effective_preset,
            pixels_per_inch=payload.pixels_per_inch,
            fabric_width_inches=payload.fabric_width_inches,
            inspected_length_inches=payload.inspected_length_inches,
            image_width=payload.image_width,
            image_height=payload.image_height,
            frames_processed=payload.frames_processed,
            frame_dimensions=payload.frame_dimensions,
            media_type=payload.media_type,
            custom_grade_a_max=payload.custom_grade_a_max,
            custom_grade_b_max=payload.custom_grade_b_max,
        )
    )
    if payload.analysis_id:
        history_service.update_roll_after_recalculation(
            payload.analysis_id, summary, grading_preset=effective_preset
        )
    return RecalculateGradeResponse(
        **summary.model_dump(),
        detections=active_scored,
        dismissed_detections=dismissed_scored,
        dismissed_count=len(dismissed_scored),
        frame_summaries=frame_summaries,
    )


@router.get("/grading/thresholds", response_model=ThresholdConfigResponse)
def read_thresholds(
    _principal: Annotated[AuthenticatedPrincipal, Depends(require_manager)],
) -> ThresholdConfigResponse:
    """Inspect active ASTM buyer preset thresholds and calibration defaults."""
    return get_threshold_configuration()


@router.post("/grading/thresholds", response_model=ThresholdConfigResponse)
@router.put("/grading/thresholds", response_model=ThresholdConfigResponse)
def override_thresholds(
    override: ThresholdOverrideRequest,
    _principal: Annotated[AuthenticatedPrincipal, Depends(require_manager)],
) -> ThresholdConfigResponse:
    """Override buyer strictness cutoffs or camera calibration."""
    return update_threshold_configuration(override, role="manager")

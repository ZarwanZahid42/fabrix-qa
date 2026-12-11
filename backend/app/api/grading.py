"""ASTM D5430-13 live recalculation, strictness threshold overrides, and Golden Sample routes."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile

from app.core.security import (
    AuthenticatedPrincipal,
    UserRole,
    enforce_preset_permission,
    get_current_role,
    require_inspector,
    require_manager,
)
from app.schemas.analysis import GradingPreset
from app.schemas.grading import (
    GoldenBaselineStatus,
    RecalculateGradeRequest,
    RecalculateGradeResponse,
    ThresholdConfigResponse,
    ThresholdOverrideRequest,
)
from app.services import baseline_service, history_service
from app.services.grading_engine import (
    evaluate_roll_inspection,
    get_threshold_configuration,
    update_threshold_configuration,
)

router = APIRouter(tags=["grading"])


@router.post("/recalculate-grade", response_model=RecalculateGradeResponse)
def recalculate_grade(
    payload: RecalculateGradeRequest,
    principal: Annotated[AuthenticatedPrincipal, Depends(require_inspector)],
    grading_preset: Annotated[GradingPreset | None, Query()] = None,
) -> RecalculateGradeResponse:
    """Recalculate ASTM 4-point score and grade after operator false-positive review."""
    role = principal.role
    if (
        payload.custom_grade_a_max is not None or payload.custom_grade_b_max is not None
    ) and role != "manager":
        raise HTTPException(
            403,
            "Forbidden: manager role required to override strictness thresholds.",
        )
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
    enforce_preset_permission(effective_preset, role)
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
    _role: Annotated[UserRole, Depends(get_current_role)],
) -> ThresholdConfigResponse:
    """Inspect active ASTM buyer preset thresholds and calibration defaults."""
    return get_threshold_configuration()


@router.post("/grading/thresholds", response_model=ThresholdConfigResponse)
@router.put("/grading/thresholds", response_model=ThresholdConfigResponse)
def override_thresholds(
    override: ThresholdOverrideRequest,
    role: Annotated[Literal["manager"], Depends(require_manager)],
) -> ThresholdConfigResponse:
    """Manager-only endpoint to override buyer strictness cutoffs or calibration."""
    return update_threshold_configuration(override, role=role)


@router.get("/baseline/golden", response_model=GoldenBaselineStatus)
def inspect_golden_baseline(
    _role: Annotated[UserRole, Depends(get_current_role)],
) -> GoldenBaselineStatus:
    """Inspect the currently registered Grade-A Golden Sample reference stats."""
    return baseline_service.get_golden_baseline_status()


@router.post("/baseline/golden", response_model=GoldenBaselineStatus)
def register_golden_baseline(
    file: UploadFile,
    role: Annotated[Literal["manager"], Depends(require_manager)],
) -> GoldenBaselineStatus:
    """Manager-only endpoint to register a clean Grade-A reference fabric image."""
    return baseline_service.register_golden_upload(file, role=role)

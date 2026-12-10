"""Upload analysis, multi-image roll batch analysis, and restricted annotated-media routes."""

import re
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from app.core.security import AuthenticatedPrincipal, require_inspector
from app.schemas.analysis import AnalysisResponse, GradingPreset, RollAnalysisResponse
from app.services import analysis_service

router = APIRouter(prefix="/api", tags=["analysis"])
roll_router = APIRouter(tags=["analysis"])


@router.post("/analyze", response_model=AnalysisResponse)
@roll_router.post("/analyze", response_model=AnalysisResponse, include_in_schema=False)
def analyze(
    file: UploadFile,
    principal: Annotated[AuthenticatedPrincipal, Depends(require_inspector)],
    grading_preset: Annotated[GradingPreset, Query()] = "standard",
    preset_form: Annotated[GradingPreset | None, Form(alias="grading_preset")] = None,
    machine_id: Annotated[str | None, Query(max_length=32)] = None,
    machine_form: Annotated[str | None, Form(alias="machine_id")] = None,
    pixels_per_inch: Annotated[float | None, Query(gt=0)] = None,
    fabric_width_inches: Annotated[float | None, Query(gt=0)] = None,
    inspected_length_inches: Annotated[float | None, Query(gt=0)] = None,
    custom_grade_a_max: Annotated[float | None, Query(ge=0)] = None,
    custom_grade_b_max: Annotated[float | None, Query(gt=0)] = None,
) -> AnalysisResponse:
    """Blocking upload analysis executed in FastAPI's worker thread pool."""
    effective_preset = preset_form if preset_form is not None else grading_preset
    effective_machine = machine_form if machine_form is not None else machine_id
    return analysis_service.analyze_upload(
        file,
        grading_preset=effective_preset,
        machine_id=effective_machine,
        inspected_by=principal.full_name,
        shift=principal.shift,
        pixels_per_inch=pixels_per_inch,
        fabric_width_inches=fabric_width_inches,
        inspected_length_inches=inspected_length_inches,
        custom_grade_a_max=custom_grade_a_max,
        custom_grade_b_max=custom_grade_b_max,
        user_role=principal.role,
    )


@roll_router.post("/analyze-roll", response_model=RollAnalysisResponse)
def analyze_roll(
    files: Annotated[list[UploadFile], File(...)],
    principal: Annotated[AuthenticatedPrincipal, Depends(require_inspector)],
    grading_preset: Annotated[GradingPreset, Query()] = "standard",
    preset_form: Annotated[GradingPreset | None, Form(alias="grading_preset")] = None,
    machine_id: Annotated[str | None, Query(max_length=32)] = None,
    machine_form: Annotated[str | None, Form(alias="machine_id")] = None,
    pixels_per_inch: Annotated[float | None, Query(gt=0)] = None,
    fabric_width_inches: Annotated[float | None, Query(gt=0)] = None,
    inspected_length_inches: Annotated[float | None, Query(gt=0)] = None,
    custom_grade_a_max: Annotated[float | None, Query(ge=0)] = None,
    custom_grade_b_max: Annotated[float | None, Query(gt=0)] = None,
) -> RollAnalysisResponse:
    """Analyze 1..N uploaded fabric images as frames of a single roll under ASTM D5430-13."""
    effective_preset = preset_form if preset_form is not None else grading_preset
    effective_machine = machine_form if machine_form is not None else machine_id
    return analysis_service.analyze_roll_uploads(
        files,
        grading_preset=effective_preset,
        machine_id=effective_machine,
        inspected_by=principal.full_name,
        shift=principal.shift,
        pixels_per_inch=pixels_per_inch,
        fabric_width_inches=fabric_width_inches,
        inspected_length_inches=inspected_length_inches,
        custom_grade_a_max=custom_grade_a_max,
        custom_grade_b_max=custom_grade_b_max,
        user_role=principal.role,
    )


@router.get("/results/{analysis_id}/{filename}")
def annotated_result(analysis_id: str, filename: str) -> FileResponse:
    """Serve only published images/videos, never uploads, logs or arbitrary paths."""
    if not re.fullmatch(r"[0-9a-f]{32}", analysis_id) or filename not in {
        "annotated.png",
        "annotated.webm",
    }:
        raise HTTPException(404, "Result not found")
    directory = analysis_service.ARTIFACTS / analysis_id
    path = directory / filename
    if not (directory / "response.json").is_file() or not path.is_file():
        raise HTTPException(404, "Result not found")
    return FileResponse(
        path,
        media_type="image/png" if filename.endswith(".png") else "video/webm",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )

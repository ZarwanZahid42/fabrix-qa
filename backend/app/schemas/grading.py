"""Schemas for live grade recalculation, strictness overrides, and Golden Sample baseline."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.config import DEFAULT_FABRIC_WIDTH_INCHES, DEFAULT_PIXELS_PER_INCH
from app.schemas.analysis import (
    Detection,
    FrameGradeSummary,
    GradingPreset,
    GradingResult,
    ScoredDetection,
)


class PresetThresholds(BaseModel):
    grade_a_max: float = Field(ge=0)
    grade_b_max: float = Field(gt=0)

    @model_validator(mode="after")
    def ordered_limits(self) -> "PresetThresholds":
        if self.grade_b_max <= self.grade_a_max:
            raise ValueError("grade_b_max must be strictly greater than grade_a_max")
        return self


class ThresholdConfigResponse(BaseModel):
    presets: dict[GradingPreset, PresetThresholds]
    default_pixels_per_inch: float
    default_fabric_width_inches: float
    updated_by_role: str | None = None
    updated_at: str | None = None


class ThresholdOverrideRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    preset: GradingPreset = "standard"
    grade_a_max: float = Field(ge=0)
    grade_b_max: float = Field(gt=0)
    pixels_per_inch: float | None = Field(default=None, gt=0)
    fabric_width_inches: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def ordered_limits(self) -> "ThresholdOverrideRequest":
        if self.grade_b_max <= self.grade_a_max:
            raise ValueError("grade_b_max must be strictly greater than grade_a_max")
        return self


class RecalculateGradeRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    analysis_id: str | None = Field(default=None, max_length=64)
    detections: list[Detection] = Field(default_factory=list)
    dismissed_indices: list[int] = Field(default_factory=list)
    grading_preset: GradingPreset = "standard"
    pixels_per_inch: float = Field(default=DEFAULT_PIXELS_PER_INCH, gt=0)
    fabric_width_inches: float = Field(default=DEFAULT_FABRIC_WIDTH_INCHES, gt=0)
    inspected_length_inches: float | None = Field(default=None, gt=0)
    image_width: int | None = Field(default=None, gt=0)
    image_height: int | None = Field(default=None, gt=0)
    frames_processed: int = Field(default=1, ge=1)
    frame_dimensions: list[tuple[int | None, int | None]] | None = None
    media_type: Literal["image", "video"] = "image"
    custom_grade_a_max: float | None = Field(default=None, ge=0)
    custom_grade_b_max: float | None = Field(default=None, gt=0)


class RecalculateGradeResponse(GradingResult):
    detections: list[ScoredDetection]
    dismissed_detections: list[ScoredDetection]
    dismissed_count: int
    frame_summaries: list[FrameGradeSummary] = Field(default_factory=list)


class GoldenBaselineStatus(BaseModel):
    configured: bool
    baseline_id: str | None = None
    filename: str | None = None
    registered_at: str | None = None
    registered_by_role: str | None = None
    image_sha256: str | None = None
    width: int | None = None
    height: int | None = None
    laplacian_variance: float | None = None
    edge_density: float | None = None
    mean_intensity: float | None = None
    std_intensity: float | None = None
    grayscale_histogram: list[float] | None = None


class CertificateRequest(BaseModel):
    """Request payload for generating a downloadable PDF Roll Quality Certificate."""

    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    analysis_id: str = Field(min_length=1, max_length=64)
    roll_id: str | None = Field(default=None, max_length=64)
    operator_name: str | None = Field(default=None, max_length=120)
    fabric_width_inches: float | None = Field(default=None, gt=0)
    grading_preset: GradingPreset | None = None
    notes: str | None = Field(default=None, max_length=500)

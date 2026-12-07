"""Schemas for live grade recalculation, strictness overrides, Golden Sample, and certificates."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.config import DEFAULT_FABRIC_WIDTH_INCHES, DEFAULT_PIXELS_PER_INCH
from app.schemas.analysis import (
    Detection,
    FrameGradeSummary,
    GradeLetter,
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


class SpatialCoordinate(BaseModel):
    x_center_px: float
    y_center_px: float
    normalized_x: float
    normalized_y: float


class CertificateDefectRecord(BaseModel):
    observation_index: int
    class_name: str
    confidence: float
    xyxy: tuple[float, float, float, float]
    width_inches: float
    height_inches: float
    max_dimension_inches: float
    penalty_points: int
    needs_review: bool
    review_reason: str | None = None
    spatial_coordinates: SpatialCoordinate
    frame_index: int | None = None
    time_seconds: float | None = None
    dismissed: bool = False


class AlignmentReport(BaseModel):
    track_alignment_warning: bool
    message: str | None = None
    aligned_track_x: float | None = None
    aligned_defect_count: int = 0


class BaselineComparisonReport(BaseModel):
    baseline_configured: bool
    baseline_similarity_score: float | None = None
    weave_deviation_flag: bool = False


class SignOffMetadata(BaseModel):
    submitted_by_role: Literal["operator", "manager"]
    operator_name: str | None = None
    manager_name: str | None = None
    operator_verified: bool = False
    manager_approved: bool = False
    signed_off_at: str
    notes: str | None = None


class CertificateRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    roll_id: str | None = None
    analysis_id: str | None = None
    detections: list[Detection] | None = None
    dismissed_indices: list[int] = Field(default_factory=list)
    grading_preset: GradingPreset = "standard"
    pixels_per_inch: float = Field(default=DEFAULT_PIXELS_PER_INCH, gt=0)
    fabric_width_inches: float = Field(default=DEFAULT_FABRIC_WIDTH_INCHES, gt=0)
    inspected_length_inches: float | None = Field(default=None, gt=0)
    image_width: int | None = Field(default=None, gt=0)
    image_height: int | None = Field(default=None, gt=0)
    frames_processed: int | None = Field(default=None, ge=1)
    frame_dimensions: list[tuple[int | None, int | None]] | None = None
    media_type: Literal["image", "video"] | None = None
    baseline_similarity_score: float | None = Field(default=None, ge=0, le=100)
    weave_deviation_flag: bool | None = None
    operator_name: str | None = None
    manager_name: str | None = None
    operator_verified: bool = True
    manager_signoff: bool = False
    notes: str | None = None


class RollQualityCertificate(BaseModel):
    certificate_id: str
    roll_id: str
    analysis_id: str | None = None
    issued_at: str
    standard: Literal["ASTM D5430-13"] = "ASTM D5430-13"
    grading_preset: GradingPreset
    calibration: dict[str, float]
    points_per_100_sq_yds: float
    total_roll_penalty_points: int = 0
    capped_penalty_points: int
    raw_penalty_points: int
    final_grade: GradeLetter
    clean_yield_percent: float
    clean_frames_count: int = 1
    total_frames: int = 1
    frame_summaries: list[FrameGradeSummary] = Field(default_factory=list)
    defect_counts: dict[str, int]
    active_defects: list[CertificateDefectRecord]
    dismissed_false_positives: list[CertificateDefectRecord]
    alignment_warning: AlignmentReport
    baseline_comparison: BaselineComparisonReport
    sign_off: SignOffMetadata

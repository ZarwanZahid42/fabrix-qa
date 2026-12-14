"""Validated ASTM D5430-13 grading and backward-compatible /api/analyze contracts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ClassName = Literal[
    "hole",
    "weave_error",
    "stain",
    "foreign_object",
    "crease",
    "edge_damage",
    "pattern_break",
    "aitex_unmapped",
    "tilda_unmapped",
]
GradingPreset = Literal["standard", "export_strict"]
GradeLetter = Literal["A", "B", "C"]


class Detection(BaseModel):
    """One detector observation in original-frame pixel xyxy coordinates."""

    model_config = ConfigDict(allow_inf_nan=False, extra="ignore")
    class_name: ClassName
    confidence: float = Field(ge=0, le=1)
    xyxy: tuple[float, float, float, float]
    class_id: int | None = Field(default=None, ge=0, le=8)
    frame_index: int | None = Field(default=None, ge=0)
    time_seconds: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def valid_box(self) -> "Detection":
        """Reject malformed boxes, never silently repair grade input."""
        x1, y1, x2, y2 = self.xyxy
        if not (0 <= x1 < x2 and 0 <= y1 < y2):
            raise ValueError("Expected nonnegative xyxy with positive width/height")
        return self


class ClassBreakdown(BaseModel):
    count: int
    points: int


class ScoredDetection(Detection):
    """Detection enriched with physical ASTM dimensions, points, and review status."""

    penalty_points: int = Field(ge=1, le=4)
    width_inches: float = Field(default=0.0, ge=0)
    height_inches: float = Field(default=0.0, ge=0)
    max_dimension_inches: float = Field(default=0.0, ge=0)
    normalized_x_center: float = Field(default=0.0, ge=0, le=1)
    normalized_y_center: float = Field(default=0.0, ge=0, le=1)
    needs_review: bool = False
    review_reason: str | None = None


class GradingResult(BaseModel):
    """ASTM D5430-13 normalized 4-point roll/sample grading summary."""

    total_points: int
    raw_total_points: int
    capped_penalty_points: int
    total_roll_penalty_points: int = 0
    points_per_100_sq_yds: float
    grade: GradeLetter
    grading_standard: Literal["ASTM D5430-13"] = "ASTM D5430-13"
    grading_preset: GradingPreset = "standard"
    pixels_per_inch: float
    fabric_width_inches: float
    inspected_length_inches: float
    calibration_source: Literal[
        "assumed_demo", "manual_override", "ruler_calibrated"
    ] = "assumed_demo"
    calibration_verified: bool = False
    defect_count: int
    needs_review_count: int = 0
    clean_yield_percent: float = 100.0
    clean_frames_count: int = 1
    total_frames: int = 1
    track_alignment_warning: bool = False
    track_alignment_message: str | None = None
    aligned_track_x: float | None = None
    aligned_defect_count: int = 0
    defect_breakdown_by_class: dict[str, ClassBreakdown]
    # Keep policy/provisional tokens backward-compatible with untouched frontend parser.
    policy: Literal["demo-v1"] = "demo-v1"
    provisional: Literal[True] = True


class FrameGradeSummary(BaseModel):
    """Per-frame ASTM D5430-13 capped points and grade within a multi-image fabric roll."""

    frame_index: int = Field(ge=0)
    frame_points: int = Field(ge=0, le=4)
    raw_frame_points: int = Field(ge=0)
    points_per_100_sq_yds: float = Field(ge=0)
    frame_grade: GradeLetter
    defect_count: int = Field(ge=0)


class AnalysisResponse(GradingResult):
    """Enriched /api/analyze response preserving all existing frontend fields."""

    roll_id: str | None = None
    machine_id: str = "LOOM-01"
    shift: str = "Shift A"
    inspected_by: str = "Shift Operator"
    analysis_id: str
    media_type: Literal["image", "video"]
    annotated_url: str
    preprocessed_image: str | None = None
    detections: list[ScoredDetection]
    model_sha256: str
    frames_processed: int
    counting_basis: str
    warnings: list[str]
    image_width: int | None = None
    image_height: int | None = None
    baseline_configured: bool = False
    baseline_similarity_score: float | None = None
    weave_deviation_flag: bool = False
    latency_ms: float = Field(default=0.0, ge=0)
    user_role: Literal["operator", "manager", "maintenance"] = "operator"


class RollFrameResult(BaseModel):
    """Per-frame inspection payload inside a multi-image roll batch response."""

    frame_index: int = Field(ge=0)
    analysis_id: str
    filename: str
    frame_grade: GradeLetter
    frame_points: int = Field(ge=0, le=4)
    raw_frame_points: int = Field(ge=0)
    points_per_100_sq_yds: float = Field(ge=0)
    detections: list[ScoredDetection]
    preprocessed_image: str | None = None
    heatmap_image: str | None = None
    original_image: str | None = None
    annotated_url: str
    image_width: int | None = None
    image_height: int | None = None
    inspected_length_inches: float = Field(gt=0)
    baseline_configured: bool = False
    baseline_similarity_score: float | None = None
    weave_deviation_flag: bool = False
    latency_ms: float = Field(default=0.0, ge=0)


class RollAnalysisResponse(GradingResult):
    """Aggregated multi-image roll ASTM D5430-13 grading response with per-frame evidence."""

    roll_id: str
    machine_id: str = "LOOM-01"
    shift: str = "Shift A"
    inspected_by: str = "Shift Operator"
    analysis_id: str
    media_type: Literal["image"] = "image"
    annotated_url: str
    preprocessed_image: str | None = None
    frames_processed: int = Field(ge=1)
    frames: list[RollFrameResult]
    frame_summaries: list[FrameGradeSummary]
    detections: list[ScoredDetection]
    model_sha256: str
    counting_basis: str
    warnings: list[str]
    image_width: int | None = None
    image_height: int | None = None
    baseline_configured: bool = False
    baseline_similarity_score: float | None = None
    weave_deviation_flag: bool = False
    latency_ms: float = Field(default=0.0, ge=0)
    user_role: Literal["operator", "manager", "maintenance"] = "operator"

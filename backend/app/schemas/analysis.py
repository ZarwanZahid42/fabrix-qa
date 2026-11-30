"""Validated local-demo API contract; coordinates are original-image pixel xyxy."""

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


class Detection(BaseModel):
    """One detector observation, not necessarily a unique physical video defect."""

    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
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


class GradingResult(BaseModel):
    total_points: int
    grade: Literal["A", "B", "C", "D"]
    defect_count: int
    defect_breakdown_by_class: dict[str, ClassBreakdown]
    policy: Literal["demo-v1"] = "demo-v1"
    provisional: Literal[True] = True


class ScoredDetection(Detection):
    penalty_points: int = Field(ge=1, le=4)


class AnalysisResponse(GradingResult):
    analysis_id: str
    media_type: Literal["image", "video"]
    annotated_url: str
    detections: list[ScoredDetection]
    model_sha256: str
    frames_processed: int
    counting_basis: Literal[
        "image observations", "frame observations (not deduplicated)"
    ]
    warnings: list[str]

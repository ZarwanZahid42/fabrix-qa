"""Pydantic v2 contracts for persistent Roll Inspection History and Industrial Yield Analytics."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.analysis import (
    ApprovalStatus,
    ClassBreakdown,
    GradeLetter,
    GradingPreset,
    ScoredDetection,
)


class RollHistoryItem(BaseModel):
    """Persisted roll inspection summary row for /api/history and /history."""

    analysis_id: str
    roll_id: str
    timestamp: str
    media_type: Literal["image", "video"]
    preset: GradingPreset
    total_points: int
    points_per_100_sq_yds: float
    grade: GradeLetter
    clean_yield_percent: float
    frames_processed: int
    defect_count: int
    defect_breakdown_by_class: dict[str, ClassBreakdown]
    annotated_url: str
    warnings: list[str]
    machine_id: str = "LOOM-01"
    shift: str = "Shift A"
    inspected_by: str = "QA Manager"
    fabric_width_inches: float = 60.0
    inspected_length_inches: float = 36.0
    pixels_per_inch: float = 10.6667
    calibration_source: str = "assumed_demo"
    calibration_verified: bool = False
    track_alignment_warning: bool = False
    aligned_track_x: float | None = None
    approval_status: ApprovalStatus = "pending"
    decision_by: str | None = None
    decision_at: str | None = None


class RollDecisionRequest(BaseModel):
    """Manager approval or decline decision payload for Grade B/C rolls."""

    decision: Literal["approved", "declined"]


class RollHistoryDetail(RollHistoryItem):
    """Full inspection detail for /api/history/{analysis_id}, including detections when available."""

    detections: list[ScoredDetection] = Field(default_factory=list)


class HistorySummaryCounts(BaseModel):
    """Aggregate summary counts across all persisted inspections (unfiltered)."""

    total_rolls: int
    grade_a_count: int
    grade_b_count: int
    grade_c_count: int
    average_yield_percent: float


class RollHistoryListResponse(BaseModel):
    """Paginated and filterable roll history payload."""

    items: list[RollHistoryItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    summary: HistorySummaryCounts


class GradeDistributionItem(BaseModel):
    """Count and percentage share for a single ASTM grade band."""

    grade: GradeLetter
    count: int
    percentage: float


class DefectClassAnalyticsItem(BaseModel):
    """Aggregate frequency and ASTM penalty contribution for one defect class."""

    class_name: str
    count: int
    points: int
    percentage: float


class YieldTrendPoint(BaseModel):
    """Chronological inspection point for yield & defect rate trend charts."""

    analysis_id: str
    roll_id: str
    timestamp: str
    grade: GradeLetter
    clean_yield_percent: float
    points_per_100_sq_yds: float
    defect_count: int
    total_points: int
    machine_id: str


class AnalyticsResponse(BaseModel):
    """Aggregate industrial yield analytics payload for /api/analytics and /analytics."""

    total_rolls_inspected: int
    average_yield_percent: float
    pass_rate_percent: float
    total_sq_yds_inspected: float
    total_frames_inspected: int
    total_defects_detected: int
    top_recurring_defect: str | None = None
    top_recurring_defect_count: int = 0
    grade_distribution: list[GradeDistributionItem]
    defect_breakdown: list[DefectClassAnalyticsItem]
    yield_trend: list[YieldTrendPoint]
    recurring_defect_alerts: list[str]

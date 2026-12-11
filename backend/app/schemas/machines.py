"""Pydantic v2 contracts for Module 7 Machine Health & Maintenance Portal APIs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MachineIssueType = Literal[
    "Track Alignment Drift",
    "Repeated Hole Pattern",
    "Oil Contamination",
    "Grade-C Threshold Exceeded",
]
MachineSeverity = Literal["Warning", "Critical"]
MachineReportStatus = Literal["Open", "Resolved"]
LoomHealthStatus = Literal["Healthy", "Warning", "Critical"]


class MachineReportItem(BaseModel):
    """Single machine/loom defect & maintenance report row."""

    id: int
    report_code: str
    machine_id: str
    roll_code: str
    issue_type: MachineIssueType
    severity: MachineSeverity
    defect_count: int = Field(ge=1)
    x_track_percent: float | None = None
    status: MachineReportStatus
    resolved_by: str | None = None
    resolution_note: str | None = None
    resolved_at: str | None = None
    created_at: str


class ResolveMachineReportRequest(BaseModel):
    """Payload for PATCH /machines/reports/{report_id}/resolve."""

    model_config = ConfigDict(extra="forbid")
    resolution_note: str = Field(min_length=3, max_length=500)

    @field_validator("resolution_note")
    @classmethod
    def clean_note(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Resolution note must contain at least 3 characters.")
        return cleaned


class LoomHealthCard(BaseModel):
    """Aggregated operational health status for a single weaving loom."""

    machine_id: str
    status: LoomHealthStatus
    open_reports_count: int = Field(ge=0)
    total_rolls_inspected: int = Field(ge=0)
    average_clean_yield_percent: float = Field(ge=0, le=100)
    recurring_track_warning: bool = False
    latest_x_track_percent: float | None = None


class MachineHealthSummaryResponse(BaseModel):
    """Top-level KPI summary and per-loom health status cards for /maintenance."""

    active_looms_monitored: int = Field(ge=0)
    open_maintenance_alerts: int = Field(ge=0)
    most_frequent_fault: str
    most_frequent_fault_count: int = Field(ge=0)
    resolved_issues_count: int = Field(ge=0)
    looms: list[LoomHealthCard]

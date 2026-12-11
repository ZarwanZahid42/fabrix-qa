"""Schemas for Grade-C manager escalation acknowledgements."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EscalationAcknowledgeRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    analysis_id: str | None = None
    roll_id: str | None = None
    grade: Literal["C"] = "C"
    points_per_100_sq_yds: float | None = Field(default=None, ge=0)
    manager_name: str | None = None
    action_taken: str | None = None


class EscalationAcknowledgeResponse(BaseModel):
    escalation_id: str
    analysis_id: str | None = None
    roll_id: str | None = None
    grade: str
    points_per_100_sq_yds: float | None = None
    acknowledged_by_role: Literal["manager"] = "manager"
    manager_name: str | None = None
    action_taken: str | None = None
    acknowledged_at: str

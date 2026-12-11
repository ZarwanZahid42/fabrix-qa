"""Manager-restricted Grade-C escalation acknowledgement endpoints."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends

from app.core.security import UserRole, get_current_role, require_manager
from app.schemas.alert import (
    EscalationAcknowledgeRequest,
    EscalationAcknowledgeResponse,
)
from app.services import report_service

router = APIRouter(tags=["alerts"])


@router.post("/alerts/acknowledge", response_model=EscalationAcknowledgeResponse)
def acknowledge_grade_c_alert(
    payload: EscalationAcknowledgeRequest,
    role: Annotated[Literal["manager"], Depends(require_manager)],
) -> EscalationAcknowledgeResponse:
    """Manager-only action to acknowledge a Grade-C quality escalation."""
    return report_service.acknowledge_escalation(payload, role=role)


@router.get("/alerts/escalations", response_model=list[EscalationAcknowledgeResponse])
def get_acknowledged_alerts(
    _role: Annotated[UserRole, Depends(get_current_role)],
) -> list[EscalationAcknowledgeResponse]:
    """List acknowledged Grade-C escalations."""
    return report_service.list_escalations()

"""Grade-C quality escalation acknowledgement endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedPrincipal, require_manager
from app.schemas.alert import (
    EscalationAcknowledgeRequest,
    EscalationAcknowledgeResponse,
)
from app.services import report_service

router = APIRouter(tags=["alerts"])


@router.post("/alerts/acknowledge", response_model=EscalationAcknowledgeResponse)
def acknowledge_grade_c_alert(
    payload: EscalationAcknowledgeRequest,
    _principal: Annotated[AuthenticatedPrincipal, Depends(require_manager)],
) -> EscalationAcknowledgeResponse:
    """Acknowledge a Grade-C quality escalation."""
    return report_service.acknowledge_escalation(payload, role="manager")


@router.get("/alerts/escalations", response_model=list[EscalationAcknowledgeResponse])
def get_acknowledged_alerts(
    _principal: Annotated[AuthenticatedPrincipal, Depends(require_manager)],
) -> list[EscalationAcknowledgeResponse]:
    """List acknowledged Grade-C escalations."""
    return report_service.list_escalations()

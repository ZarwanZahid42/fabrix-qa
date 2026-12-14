"""Grade-C escalation acknowledgement store.

Note: PDF certificates and automated PDF reports are deferred to FYP 2 and
are not part of the current FYP 1 implementation.
"""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime
from typing import Literal

from app.schemas.alert import (
    EscalationAcknowledgeRequest,
    EscalationAcknowledgeResponse,
)

_ESCALATION_LOCK = threading.Lock()
_ESCALATIONS: list[EscalationAcknowledgeResponse] = []


def reset_escalations() -> None:
    """Clear in-memory escalation audit log (used in tests)."""
    with _ESCALATION_LOCK:
        _ESCALATIONS.clear()


def acknowledge_escalation(
    payload: EscalationAcknowledgeRequest,
    role: Literal["manager"] = "manager",
) -> EscalationAcknowledgeResponse:
    """Record a manager-authorized Grade-C escalation acknowledgement."""
    entry = EscalationAcknowledgeResponse(
        escalation_id=uuid.uuid4().hex,
        analysis_id=payload.analysis_id,
        roll_id=payload.roll_id,
        grade=payload.grade,
        points_per_100_sq_yds=payload.points_per_100_sq_yds,
        acknowledged_by_role=role,
        manager_name=payload.manager_name,
        action_taken=payload.action_taken
        or "Grade-C escalation reviewed and acknowledged",
        acknowledged_at=datetime.now(UTC).isoformat(),
    )
    with _ESCALATION_LOCK:
        _ESCALATIONS.append(entry)
    return entry


def list_escalations() -> list[EscalationAcknowledgeResponse]:
    """Return recorded Grade-C escalation acknowledgements."""
    with _ESCALATION_LOCK:
        return list(_ESCALATIONS)

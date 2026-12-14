"""Roll Inspection History and Industrial Yield Analytics REST endpoints."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.core.security import AuthenticatedPrincipal, require_manager
from app.schemas.analysis import GradeLetter
from app.schemas.history import (
    AnalyticsResponse,
    RollDecisionRequest,
    RollHistoryDetail,
    RollHistoryItem,
    RollHistoryListResponse,
)
from app.services import history_service

router = APIRouter(tags=["history-analytics"])


@router.get("/history", response_model=RollHistoryListResponse)
def get_roll_history(
    _principal: Annotated[AuthenticatedPrincipal, Depends(require_manager)],
    grade: Annotated[GradeLetter | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=80)] = None,
    sort: Annotated[Literal["newest", "oldest"], Query()] = "newest",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> RollHistoryListResponse:
    """Return paginated and filterable roll inspection history."""
    return history_service.list_roll_history(
        grade=grade,
        search=search,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/history/{analysis_id}", response_model=RollHistoryDetail)
def get_roll_history_item(
    analysis_id: str,
    _principal: Annotated[AuthenticatedPrincipal, Depends(require_manager)],
) -> RollHistoryDetail:
    """Return full saved inspection details for a single roll."""
    return history_service.get_roll_history_detail(analysis_id)


@router.post("/history/{analysis_id}/decision", response_model=RollHistoryItem)
def decide_roll_status(
    analysis_id: str,
    payload: RollDecisionRequest,
    principal: Annotated[AuthenticatedPrincipal, Depends(require_manager)],
) -> RollHistoryItem:
    """Approve or decline a Grade B or Grade C roll in persistent SQLite history."""
    return history_service.update_roll_decision(
        analysis_id,
        decision=payload.decision,
        decided_by=principal.full_name,
    )


@router.get("/analytics", response_model=AnalyticsResponse)
def get_industrial_analytics(
    _principal: Annotated[AuthenticatedPrincipal, Depends(require_manager)],
) -> AnalyticsResponse:
    """Return aggregate industrial yield metrics, grade distribution, and defect trends."""
    return history_service.get_yield_analytics()

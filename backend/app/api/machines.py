"""Module 7 Machine Health & Maintenance Portal API endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.security import AuthenticatedPrincipal, require_maintenance_access
from app.schemas.machines import (
    MachineHealthSummaryResponse,
    MachineReportItem,
    MachineReportStatus,
    ResolveMachineReportRequest,
)
from app.services import machine_report_service

router = APIRouter(prefix="/machines", tags=["machines"])


@router.get("/summary", response_model=MachineHealthSummaryResponse)
def read_machine_health_summary(
    _principal: Annotated[AuthenticatedPrincipal, Depends(require_maintenance_access)],
) -> MachineHealthSummaryResponse:
    """Return aggregated loom KPI metrics and per-loom health status cards."""
    return machine_report_service.get_machine_health_summary()


@router.get("/reports", response_model=list[MachineReportItem])
def read_machine_reports(
    _principal: Annotated[AuthenticatedPrincipal, Depends(require_maintenance_access)],
    machine_id: Annotated[str | None, Query(max_length=32)] = None,
    status: Annotated[MachineReportStatus | None, Query()] = None,
) -> list[MachineReportItem]:
    """Return machine defect reports filtered by loom ID or Open/Resolved status."""
    return machine_report_service.list_machine_reports(
        machine_id=machine_id,
        status=status,
    )


@router.patch("/reports/{report_id}/resolve", response_model=MachineReportItem)
def resolve_machine_issue(
    report_id: int,
    payload: ResolveMachineReportRequest,
    principal: Annotated[AuthenticatedPrincipal, Depends(require_maintenance_access)],
) -> MachineReportItem:
    """Resolve an open machine maintenance report with technician note and audit attribution."""
    return machine_report_service.resolve_machine_report(
        report_id=report_id,
        resolution_note=payload.resolution_note,
        resolved_by=principal.full_name,
    )

"""Auto-generation, querying, KPI aggregation, and resolution of machine defect reports."""

from __future__ import annotations

import re
from collections import Counter
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import session_scope
from app.db.models import InspectionRollORM, MachineReportORM
from app.schemas.analysis import GradeLetter, ScoredDetection
from app.schemas.machines import (
    LoomHealthCard,
    LoomHealthStatus,
    MachineHealthSummaryResponse,
    MachineIssueType,
    MachineReportItem,
    MachineReportStatus,
    MachineSeverity,
)

MONITORED_LOOMS: tuple[str, ...] = ("LOOM-01", "LOOM-02", "LOOM-03")
_MACHINE_ID_RE = re.compile(r"^LOOM-\d{2}$")


def normalize_machine_id(raw_machine_id: str | None) -> str:
    """Validate and normalize loom identifier (defaults to LOOM-01)."""
    if raw_machine_id is None or not raw_machine_id.strip():
        return "LOOM-01"
    cleaned = raw_machine_id.strip().upper()
    if not _MACHINE_ID_RE.fullmatch(cleaned):
        raise HTTPException(
            status_code=422,
            detail=f"Invalid machine_id '{raw_machine_id}'. Expected format like 'LOOM-01'.",
        )
    return cleaned


def _to_report_item(row: MachineReportORM) -> MachineReportItem:
    return MachineReportItem(
        id=row.id,
        report_code=f"MNT-{row.id:04d}",
        machine_id=row.machine_id,
        roll_code=row.roll_code,
        issue_type=row.issue_type,  # type: ignore[arg-type]
        severity=row.severity,  # type: ignore[arg-type]
        defect_count=row.defect_count,
        x_track_percent=row.x_track_percent,
        status=row.status,  # type: ignore[arg-type]
        resolved_by=row.resolved_by,
        resolution_note=row.resolution_note,
        resolved_at=row.resolved_at,
        created_at=row.created_at,
    )


def auto_generate_reports_in_session(
    session: Session,
    *,
    machine_id: str,
    roll_code: str,
    grade: GradeLetter,
    track_alignment_warning: bool,
    aligned_track_x: float | None,
    aligned_defect_count: int,
    defect_counts: dict[str, int],
    detections: list[ScoredDetection],
    created_at: str,
) -> list[MachineReportORM]:
    """Create MachineReportORM rows when alignment drift, Grade C, or repeated severe defects occur."""
    specs: list[tuple[MachineIssueType, MachineSeverity, int, float | None]] = []
    x_pct = round(aligned_track_x * 100.0, 1) if aligned_track_x is not None else None
    total_defects = max(1, sum(defect_counts.values()), len(detections))

    if track_alignment_warning:
        sev: MachineSeverity = (
            "Critical" if (grade == "C" or aligned_defect_count >= 3) else "Warning"
        )
        specs.append(
            (
                "Track Alignment Drift",
                sev,
                max(2, aligned_defect_count),
                x_pct,
            )
        )

    if grade == "C":
        specs.append(
            (
                "Grade-C Threshold Exceeded",
                "Critical",
                total_defects,
                x_pct,
            )
        )

    hole_count = int(defect_counts.get("hole", 0))
    stain_count = int(defect_counts.get("stain", 0))
    severe_box_count = sum(1 for det in detections if det.penalty_points >= 4)

    if hole_count >= 2:
        hole_sev: MachineSeverity = "Critical" if hole_count >= 3 else "Warning"
        specs.append(("Repeated Hole Pattern", hole_sev, hole_count, x_pct))
    elif stain_count >= 2:
        specs.append(("Oil Contamination", "Warning", stain_count, None))
    elif severe_box_count >= 2 and not specs:
        specs.append(("Repeated Hole Pattern", "Warning", severe_box_count, x_pct))

    created_rows: list[MachineReportORM] = []
    for issue_type, severity, count_val, x_track in specs:
        report = MachineReportORM(
            machine_id=machine_id,
            roll_code=roll_code,
            issue_type=issue_type,
            severity=severity,
            defect_count=max(1, count_val),
            x_track_percent=x_track,
            status="Open",
            resolved_by=None,
            resolution_note=None,
            resolved_at=None,
            created_at=created_at,
        )
        session.add(report)
        created_rows.append(report)

    if created_rows:
        session.flush()
    return created_rows


def make_roll_code(analysis_id: str) -> str:
    """Derive a stable roll reference code from an analysis ID (no history ledger required)."""
    return f"ROLL-{analysis_id[:8].upper()}"


def record_faults_for_inspection(
    *,
    machine_id: str,
    roll_code: str,
    grade: GradeLetter,
    track_alignment_warning: bool,
    aligned_track_x: float | None,
    aligned_defect_count: int,
    defect_counts: dict[str, int],
    detections: list[ScoredDetection],
) -> list[MachineReportItem]:
    """Persist auto-generated machine fault reports for a completed inspection."""
    with session_scope() as session:
        rows = auto_generate_reports_in_session(
            session,
            machine_id=machine_id,
            roll_code=roll_code,
            grade=grade,
            track_alignment_warning=track_alignment_warning,
            aligned_track_x=aligned_track_x,
            aligned_defect_count=aligned_defect_count,
            defect_counts=defect_counts,
            detections=detections,
            created_at=datetime.now(UTC).isoformat(),
        )
        session.commit()
        return [_to_report_item(row) for row in rows]


def list_machine_reports(
    *,
    machine_id: str | None = None,
    status: MachineReportStatus | None = None,
) -> list[MachineReportItem]:
    """Return persisted machine defect reports ordered Open-first then newest-first."""
    with session_scope() as session:
        stmt = select(MachineReportORM)
        if machine_id is not None and machine_id.strip():
            stmt = stmt.where(MachineReportORM.machine_id == machine_id.strip().upper())
        if status is not None:
            stmt = stmt.where(MachineReportORM.status == status)

        rows = list(session.scalars(stmt).all())
        rows.sort(
            key=lambda r: (
                0 if r.status == "Open" else 1,
                r.created_at,
                r.id,
            ),
            reverse=False,
        )
        # Within Open and within Resolved groups, sort newest-first!
        open_rows = sorted(
            (r for r in rows if r.status == "Open"),
            key=lambda r: (r.created_at, r.id),
            reverse=True,
        )
        resolved_rows = sorted(
            (r for r in rows if r.status != "Open"),
            key=lambda r: (r.created_at, r.id),
            reverse=True,
        )
        return [_to_report_item(r) for r in [*open_rows, *resolved_rows]]


def resolve_machine_report(
    *,
    report_id: int,
    resolution_note: str,
    resolved_by: str,
) -> MachineReportItem:
    """Mark an open machine maintenance report as Resolved with technician attribution."""
    with session_scope() as session:
        report = session.scalar(
            select(MachineReportORM).where(MachineReportORM.id == report_id)
        )
        if report is None:
            raise HTTPException(
                status_code=404,
                detail=f"Machine report #{report_id} was not found.",
            )
        report.status = "Resolved"
        report.resolved_by = resolved_by
        report.resolution_note = resolution_note.strip()
        report.resolved_at = datetime.now(UTC).isoformat()
        session.commit()
        session.refresh(report)
        return _to_report_item(report)


def get_machine_health_summary() -> MachineHealthSummaryResponse:
    """Compute top-level loom maintenance KPIs and per-loom health cards."""
    with session_scope() as session:
        all_reports = list(session.scalars(select(MachineReportORM)).all())
        all_rolls = list(session.scalars(select(InspectionRollORM)).all())

    open_reports = [r for r in all_reports if r.status == "Open"]
    resolved_reports = [r for r in all_reports if r.status == "Resolved"]

    fault_counter = Counter(r.issue_type for r in all_reports)
    if fault_counter:
        top_fault, top_fault_count = fault_counter.most_common(1)[0]
    else:
        top_fault, top_fault_count = "None", 0

    observed_looms = sorted(
        {
            *MONITORED_LOOMS,
            *(r.machine_id for r in all_rolls),
            *(r.machine_id for r in all_reports),
        }
    )

    loom_cards: list[LoomHealthCard] = []
    for loom_id in observed_looms:
        loom_rolls = [r for r in all_rolls if r.machine_id == loom_id]
        loom_open = [r for r in open_reports if r.machine_id == loom_id]

        if any(r.severity == "Critical" for r in loom_open):
            loom_status: LoomHealthStatus = "Critical"
        elif loom_open:
            loom_status = "Warning"
        else:
            loom_status = "Healthy"

        avg_yield = (
            round(
                sum(r.clean_yield_percent for r in loom_rolls) / len(loom_rolls),
                1,
            )
            if loom_rolls
            else 100.0
        )

        open_track_reports = sorted(
            (r for r in loom_open if r.issue_type == "Track Alignment Drift"),
            key=lambda r: (r.created_at, r.id),
            reverse=True,
        )
        recurring_track = len(open_track_reports) > 0
        latest_x_pct = (
            open_track_reports[0].x_track_percent if open_track_reports else None
        )

        loom_cards.append(
            LoomHealthCard(
                machine_id=loom_id,
                status=loom_status,
                open_reports_count=len(loom_open),
                total_rolls_inspected=len(loom_rolls),
                average_clean_yield_percent=avg_yield,
                recurring_track_warning=recurring_track,
                latest_x_track_percent=latest_x_pct,
            )
        )

    return MachineHealthSummaryResponse(
        active_looms_monitored=len(loom_cards),
        open_maintenance_alerts=len(open_reports),
        most_frequent_fault=top_fault,
        most_frequent_fault_count=top_fault_count,
        resolved_issues_count=len(resolved_reports),
        looms=loom_cards,
    )

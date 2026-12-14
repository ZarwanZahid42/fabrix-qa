"""Persistent SQLite roll inspection history store and industrial yield analytics."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select

from app.db.database import session_scope
from app.db.models import InspectionRollORM
from app.schemas.analysis import (
    AnalysisResponse,
    ApprovalStatus,
    ClassBreakdown,
    GradeLetter,
    GradingPreset,
    GradingResult,
    RollAnalysisResponse,
    ScoredDetection,
)
from app.schemas.history import (
    AnalyticsResponse,
    DefectClassAnalyticsItem,
    GradeDistributionItem,
    HistorySummaryCounts,
    RollHistoryDetail,
    RollHistoryItem,
    RollHistoryListResponse,
    YieldTrendPoint,
)

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = ROOT / "artifacts/demo"


def _normalize_grade(raw: str) -> GradeLetter:
    if raw == "B":
        return "B"
    if raw == "C":
        return "C"
    return "A"


def _normalize_preset(raw: str) -> GradingPreset:
    return "export_strict" if raw == "export_strict" else "standard"


def _normalize_media_type(raw: str) -> Literal["image", "video"]:
    return "video" if raw == "video" else "image"


def default_approval_status_for_grade(grade: GradeLetter) -> ApprovalStatus:
    """Grade A rolls are auto-approved; Grade B and C rolls require manager review."""
    return "approved" if grade == "A" else "pending"


def _normalize_approval_status(raw: str | None, grade: GradeLetter) -> ApprovalStatus:
    if raw == "approved":
        return "approved"
    if raw == "declined":
        return "declined"
    if raw == "pending":
        return "pending"
    return default_approval_status_for_grade(grade)


def _parse_breakdown_json(
    breakdown_json: str, counts_json: str
) -> dict[str, ClassBreakdown]:
    raw_obj: object = None
    try:
        raw_obj = json.loads(breakdown_json or "{}")
    except json.JSONDecodeError:
        raw_obj = {}
    if isinstance(raw_obj, dict) and raw_obj:
        parsed: dict[str, ClassBreakdown] = {}
        for cls_name, val in raw_obj.items():
            if isinstance(val, dict):
                parsed[str(cls_name)] = ClassBreakdown(
                    count=int(val.get("count", 0)),
                    points=int(val.get("points", 0)),
                )
        if parsed:
            return parsed

    try:
        counts_obj = json.loads(counts_json or "{}")
    except json.JSONDecodeError:
        counts_obj = {}
    if isinstance(counts_obj, dict):
        return {
            str(cls_name): ClassBreakdown(count=int(cnt), points=0)
            for cls_name, cnt in counts_obj.items()
            if isinstance(cnt, (int, float))
        }
    return {}


def _parse_warnings_json(warnings_json: str) -> list[str]:
    try:
        parsed = json.loads(warnings_json or "[]")
    except json.JSONDecodeError:
        return []
    if isinstance(parsed, list):
        return [str(item) for item in parsed]
    return []


def _to_history_item(row: InspectionRollORM) -> RollHistoryItem:
    return RollHistoryItem(
        analysis_id=row.analysis_id or row.roll_code,
        roll_id=row.roll_code,
        timestamp=row.created_at,
        media_type=_normalize_media_type(row.media_type),
        preset=_normalize_preset(row.grading_preset),
        total_points=row.total_roll_penalty_points,
        points_per_100_sq_yds=round(float(row.points_per_100_sq_yds), 2),
        grade=_normalize_grade(row.grade),
        clean_yield_percent=round(float(row.clean_yield_percent), 2),
        frames_processed=row.total_frames,
        defect_count=row.defect_count,
        defect_breakdown_by_class=_parse_breakdown_json(
            row.defect_breakdown_json, row.defect_counts_json
        ),
        annotated_url=row.annotated_url,
        warnings=_parse_warnings_json(row.warnings_json),
        machine_id=row.machine_id,
        shift=row.shift,
        inspected_by=row.inspected_by,
        fabric_width_inches=float(row.fabric_width_inches),
        inspected_length_inches=float(row.inspected_length_inches),
        pixels_per_inch=float(row.pixels_per_inch),
        calibration_source=row.calibration_source,
        calibration_verified=bool(row.calibration_verified),
        track_alignment_warning=bool(row.track_alignment_warning),
        aligned_track_x=row.aligned_track_x,
        approval_status=_normalize_approval_status(
            getattr(row, "approval_status", None), _normalize_grade(row.grade)
        ),
        decision_by=getattr(row, "decision_by", None),
        decision_at=getattr(row, "decision_at", None),
    )


def make_roll_code(analysis_id: str) -> str:
    """Derive a deterministic, human-readable roll identifier from an analysis UUID."""
    return f"ROLL-{analysis_id[:8].upper()}"


def save_roll_inspection(
    response: AnalysisResponse | RollAnalysisResponse,
    *,
    roll_id: str | None = None,
) -> RollHistoryItem:
    """Persist a completed /api/analyze or /analyze-roll result to SQLite."""
    effective_roll_id = (
        (roll_id or response.roll_id or f"ROLL-{response.analysis_id[:8].upper()}")
        .strip()
        .upper()
    )
    breakdown_dict = {
        name: {"count": entry.count, "points": entry.points}
        for name, entry in response.defect_breakdown_by_class.items()
    }
    counts_dict = {
        name: entry.count for name, entry in response.defect_breakdown_by_class.items()
    }
    created_at = datetime.now(UTC).isoformat()
    initial_approval = default_approval_status_for_grade(response.grade)
    initial_decision_by = (
        "Auto-Approved (Grade A)" if initial_approval == "approved" else None
    )
    initial_decision_at = created_at if initial_approval == "approved" else None

    with session_scope() as session:
        existing = session.scalar(
            select(InspectionRollORM).where(
                InspectionRollORM.analysis_id == response.analysis_id
            )
        )
        if existing is None:
            existing = session.scalar(
                select(InspectionRollORM).where(
                    InspectionRollORM.roll_code == effective_roll_id
                )
            )

        if existing is None:
            row = InspectionRollORM(
                roll_code=effective_roll_id,
                analysis_id=response.analysis_id,
                machine_id=response.machine_id,
                shift=response.shift,
                inspected_by=response.inspected_by,
                media_type=response.media_type,
                grading_preset=response.grading_preset,
                total_frames=response.frames_processed,
                defect_count=response.defect_count,
                total_roll_penalty_points=response.total_roll_penalty_points,
                points_per_100_sq_yds=response.points_per_100_sq_yds,
                clean_yield_percent=response.clean_yield_percent,
                grade=response.grade,
                defect_counts_json=json.dumps(counts_dict),
                defect_breakdown_json=json.dumps(breakdown_dict),
                annotated_url=response.annotated_url,
                warnings_json=json.dumps(response.warnings),
                fabric_width_inches=response.fabric_width_inches,
                inspected_length_inches=response.inspected_length_inches,
                pixels_per_inch=response.pixels_per_inch,
                calibration_source=response.calibration_source,
                calibration_verified=response.calibration_verified,
                track_alignment_warning=response.track_alignment_warning,
                aligned_track_x=response.aligned_track_x,
                approval_status=initial_approval,
                decision_by=initial_decision_by,
                decision_at=initial_decision_at,
                created_at=created_at,
            )
            session.add(row)
        else:
            existing.roll_code = effective_roll_id
            existing.analysis_id = response.analysis_id
            existing.machine_id = response.machine_id
            existing.shift = response.shift
            existing.inspected_by = response.inspected_by
            existing.media_type = response.media_type
            existing.grading_preset = response.grading_preset
            existing.total_frames = response.frames_processed
            existing.defect_count = response.defect_count
            existing.total_roll_penalty_points = response.total_roll_penalty_points
            existing.points_per_100_sq_yds = response.points_per_100_sq_yds
            existing.clean_yield_percent = response.clean_yield_percent
            existing.grade = response.grade
            existing.defect_counts_json = json.dumps(counts_dict)
            existing.defect_breakdown_json = json.dumps(breakdown_dict)
            existing.annotated_url = response.annotated_url
            existing.warnings_json = json.dumps(response.warnings)
            existing.fabric_width_inches = response.fabric_width_inches
            existing.inspected_length_inches = response.inspected_length_inches
            existing.pixels_per_inch = response.pixels_per_inch
            existing.calibration_source = response.calibration_source
            existing.calibration_verified = response.calibration_verified
            existing.track_alignment_warning = response.track_alignment_warning
            existing.aligned_track_x = response.aligned_track_x
            existing.approval_status = initial_approval
            existing.decision_by = initial_decision_by
            existing.decision_at = initial_decision_at
            row = existing

        session.commit()
        session.refresh(row)
        return _to_history_item(row)


def update_roll_after_recalculation(
    analysis_id: str,
    summary: GradingResult,
    *,
    grading_preset: GradingPreset,
) -> RollHistoryItem | None:
    """Update a persisted roll record after operator false-positive dismissal."""
    cleaned_id = analysis_id.strip()
    if not cleaned_id:
        return None
    breakdown_dict = {
        name: {"count": entry.count, "points": entry.points}
        for name, entry in summary.defect_breakdown_by_class.items()
    }
    counts_dict = {
        name: entry.count for name, entry in summary.defect_breakdown_by_class.items()
    }

    with session_scope() as session:
        row = session.scalar(
            select(InspectionRollORM).where(InspectionRollORM.analysis_id == cleaned_id)
        )
        if row is None:
            return None
        previous_grade = row.grade
        row.total_roll_penalty_points = summary.total_roll_penalty_points
        row.points_per_100_sq_yds = summary.points_per_100_sq_yds
        row.grade = summary.grade
        row.defect_count = summary.defect_count
        row.clean_yield_percent = summary.clean_yield_percent
        row.grading_preset = grading_preset
        row.defect_counts_json = json.dumps(counts_dict)
        row.defect_breakdown_json = json.dumps(breakdown_dict)
        row.track_alignment_warning = summary.track_alignment_warning
        row.aligned_track_x = summary.aligned_track_x
        if summary.grade == "A":
            row.approval_status = "approved"
            row.decision_by = "Auto-Approved (Grade A)"
            row.decision_at = datetime.now(UTC).isoformat()
        elif row.approval_status == "approved" or previous_grade != summary.grade:
            row.approval_status = "pending"
            row.decision_by = None
            row.decision_at = None
        session.commit()
        session.refresh(row)
        return _to_history_item(row)


def update_roll_decision(
    analysis_id: str,
    *,
    decision: Literal["approved", "declined"],
    decided_by: str,
) -> RollHistoryItem:
    """Persist a Manager Approve or Decline decision on an existing roll record."""
    cleaned = analysis_id.strip()
    if not cleaned:
        raise HTTPException(404, "Inspection record not found")

    with session_scope() as session:
        row = session.scalar(
            select(InspectionRollORM).where(InspectionRollORM.analysis_id == cleaned)
        )
        if row is None:
            row = session.scalar(
                select(InspectionRollORM).where(
                    InspectionRollORM.roll_code == cleaned.upper()
                )
            )
        if row is None:
            raise HTTPException(404, f"Inspection record '{cleaned}' was not found.")
        if row.grade == "A" and decision == "declined":
            raise HTTPException(
                422,
                "Grade A rolls are automatically approved and cannot be declined.",
            )

        row.approval_status = decision
        row.decision_by = decided_by.strip() or "QA Manager"
        row.decision_at = datetime.now(UTC).isoformat()
        session.commit()
        session.refresh(row)
        return _to_history_item(row)


def list_roll_history(
    *,
    grade: GradeLetter | None = None,
    search: str | None = None,
    sort: Literal["newest", "oldest"] = "newest",
    page: int = 1,
    page_size: int = 20,
) -> RollHistoryListResponse:
    """Return paginated, filtered, and sorted inspection roll history from SQLite."""
    with session_scope() as session:
        all_rows = list(session.scalars(select(InspectionRollORM)).all())

    total_rolls = len(all_rows)
    grade_a_count = sum(1 for r in all_rows if r.grade == "A")
    grade_b_count = sum(1 for r in all_rows if r.grade == "B")
    grade_c_count = sum(1 for r in all_rows if r.grade == "C")
    avg_yield = (
        round(sum(r.clean_yield_percent for r in all_rows) / total_rolls, 2)
        if total_rolls
        else 100.0
    )

    filtered = all_rows
    if grade is not None:
        filtered = [r for r in filtered if r.grade == grade]
    if search is not None and search.strip():
        needle = search.strip().lower()
        filtered = [
            r
            for r in filtered
            if needle in r.roll_code.lower()
            or needle in (r.analysis_id or "").lower()
            or needle in r.machine_id.lower()
        ]

    filtered.sort(
        key=lambda r: (r.created_at, r.id),
        reverse=(sort != "oldest"),
    )

    total_filtered = len(filtered)
    total_pages = max(1, math.ceil(total_filtered / page_size))
    offset = (page - 1) * page_size
    page_rows = filtered[offset : offset + page_size]

    return RollHistoryListResponse(
        items=[_to_history_item(r) for r in page_rows],
        total=total_filtered,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        summary=HistorySummaryCounts(
            total_rolls=total_rolls,
            grade_a_count=grade_a_count,
            grade_b_count=grade_b_count,
            grade_c_count=grade_c_count,
            average_yield_percent=avg_yield,
        ),
    )


def get_roll_history_detail(
    analysis_id: str,
    *,
    artifacts_root: Path | None = None,
) -> RollHistoryDetail:
    """Return full saved inspection details for a single roll by analysis_id or roll_id."""
    cleaned = analysis_id.strip()
    if not cleaned:
        raise HTTPException(404, "Inspection record not found")

    with session_scope() as session:
        row = session.scalar(
            select(InspectionRollORM).where(InspectionRollORM.analysis_id == cleaned)
        )
        if row is None:
            row = session.scalar(
                select(InspectionRollORM).where(
                    InspectionRollORM.roll_code == cleaned.upper()
                )
            )
    if row is None:
        raise HTTPException(404, f"Inspection record '{cleaned}' was not found.")

    item = _to_history_item(row)
    detections: list[ScoredDetection] = []
    root = artifacts_root or ARTIFACTS
    saved_path = root / item.analysis_id / "response.json"
    if saved_path.is_file():
        try:
            saved_payload = json.loads(saved_path.read_text(encoding="utf-8"))
            raw_dets = saved_payload.get("detections", [])
            if isinstance(raw_dets, list):
                detections = [ScoredDetection.model_validate(d) for d in raw_dets]
        except (OSError, ValueError):
            detections = []

    return RollHistoryDetail(**item.model_dump(), detections=detections)


def get_yield_analytics() -> AnalyticsResponse:
    """Compute aggregate industrial quality metrics across all persisted roll inspections."""
    with session_scope() as session:
        all_rows = list(session.scalars(select(InspectionRollORM)).all())

    all_rows.sort(key=lambda r: (r.created_at, r.id))
    total_rolls = len(all_rows)

    if total_rolls == 0:
        return AnalyticsResponse(
            total_rolls_inspected=0,
            average_yield_percent=0.0,
            pass_rate_percent=0.0,
            total_sq_yds_inspected=0.0,
            total_frames_inspected=0,
            total_defects_detected=0,
            top_recurring_defect=None,
            top_recurring_defect_count=0,
            grade_distribution=[
                GradeDistributionItem(grade="A", count=0, percentage=0.0),
                GradeDistributionItem(grade="B", count=0, percentage=0.0),
                GradeDistributionItem(grade="C", count=0, percentage=0.0),
            ],
            defect_breakdown=[],
            yield_trend=[],
            recurring_defect_alerts=[],
        )

    avg_yield = round(sum(r.clean_yield_percent for r in all_rows) / total_rolls, 2)
    grade_counts = {
        "A": sum(1 for r in all_rows if r.grade == "A"),
        "B": sum(1 for r in all_rows if r.grade == "B"),
        "C": sum(1 for r in all_rows if r.grade == "C"),
    }
    pass_rate = round((grade_counts["A"] / total_rolls) * 100.0, 2)
    total_sq_yds = round(
        sum(
            (float(r.fabric_width_inches) * float(r.inspected_length_inches)) / 1296.0
            for r in all_rows
        ),
        2,
    )
    total_frames = sum(r.total_frames for r in all_rows)
    total_defects = sum(r.defect_count for r in all_rows)

    class_counts: dict[str, int] = defaultdict(int)
    class_points: dict[str, int] = defaultdict(int)
    for row in all_rows:
        parsed = _parse_breakdown_json(
            row.defect_breakdown_json, row.defect_counts_json
        )
        for cls_name, entry in parsed.items():
            class_counts[cls_name] += entry.count
            class_points[cls_name] += entry.points

    total_class_occ = sum(class_counts.values())
    defect_breakdown = [
        DefectClassAnalyticsItem(
            class_name=cls_name,
            count=cnt,
            points=class_points[cls_name],
            percentage=(
                round((cnt / total_class_occ) * 100.0, 2) if total_class_occ else 0.0
            ),
        )
        for cls_name, cnt in sorted(
            class_counts.items(),
            key=lambda kv: (-kv[1], -class_points[kv[0]], kv[0]),
        )
    ]

    top_defect = defect_breakdown[0].class_name if defect_breakdown else None
    top_defect_count = defect_breakdown[0].count if defect_breakdown else 0

    grade_distribution = [
        GradeDistributionItem(
            grade=g,
            count=grade_counts[g],
            percentage=round((grade_counts[g] / total_rolls) * 100.0, 2),
        )
        for g in ("A", "B", "C")
    ]

    yield_trend = [
        YieldTrendPoint(
            analysis_id=r.analysis_id or r.roll_code,
            roll_id=r.roll_code,
            timestamp=r.created_at,
            grade=_normalize_grade(r.grade),
            clean_yield_percent=round(float(r.clean_yield_percent), 2),
            points_per_100_sq_yds=round(float(r.points_per_100_sq_yds), 2),
            defect_count=r.defect_count,
            total_points=r.total_roll_penalty_points,
            machine_id=r.machine_id,
        )
        for r in all_rows[-50:]
    ]

    alerts: list[str] = []
    if top_defect and top_defect_count >= 2:
        alerts.append(
            f"Recurring defect pattern: '{top_defect}' observed {top_defect_count} times across inspected rolls."
        )
    if grade_counts["C"] > 0:
        alerts.append(
            f"{grade_counts['C']} roll(s) graded C (Rejected / Review Required) out of {total_rolls} inspected."
        )
    alignment_count = sum(1 for r in all_rows if r.track_alignment_warning)
    if alignment_count > 0:
        alerts.append(
            f"X-track alignment drift flagged on {alignment_count} roll(s); schedule loom reed inspection."
        )

    return AnalyticsResponse(
        total_rolls_inspected=total_rolls,
        average_yield_percent=avg_yield,
        pass_rate_percent=pass_rate,
        total_sq_yds_inspected=total_sq_yds,
        total_frames_inspected=total_frames,
        total_defects_detected=total_defects,
        top_recurring_defect=top_defect,
        top_recurring_defect_count=top_defect_count,
        grade_distribution=grade_distribution,
        defect_breakdown=defect_breakdown,
        yield_trend=yield_trend,
        recurring_defect_alerts=alerts,
    )

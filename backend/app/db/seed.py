"""Idempotent SQLite startup seeding for demo factory users and initial loom maintenance reports."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models import MachineReportORM, UserORM

DEMO_PASSWORD: str = "Password123!"
_CACHED_DEMO_PASSWORD_HASH: str | None = None

DEMO_USER_SPECS: tuple[dict[str, str], ...] = (
    {
        "employee_id": "OP-101",
        "full_name": "Ayesha Tariq",
        "email": "operator@fabrix.com",
        "role": "operator",
        "default_shift": "Shift A",
        "created_at": "2026-12-01T08:00:00+00:00",
    },
    {
        "employee_id": "MGR-01",
        "full_name": "Kaynat Tabussum",
        "email": "manager@fabrix.com",
        "role": "manager",
        "default_shift": "Shift A",
        "created_at": "2026-12-01T08:05:00+00:00",
    },
    {
        "employee_id": "MNT-04",
        "full_name": "Bilal Ahmed",
        "email": "maintenance@fabrix.com",
        "role": "maintenance",
        "default_shift": "Shift B",
        "created_at": "2026-12-01T08:10:00+00:00",
    },
)


def _demo_password_hash() -> str:
    """Compute the Argon2id hash for the demo password once per process."""
    global _CACHED_DEMO_PASSWORD_HASH
    if _CACHED_DEMO_PASSWORD_HASH is None:
        _CACHED_DEMO_PASSWORD_HASH = hash_password(DEMO_PASSWORD)
    return _CACHED_DEMO_PASSWORD_HASH


def seed_initial_data(session: Session) -> None:
    """Seed the 3 demo factory users and initial machine defect reports if not already present."""
    pw_hash = _demo_password_hash()
    for spec in DEMO_USER_SPECS:
        existing_user = session.scalar(
            select(UserORM).where(func.lower(UserORM.email) == spec["email"].lower())
        )
        if existing_user is None:
            session.add(
                UserORM(
                    employee_id=spec["employee_id"],
                    full_name=spec["full_name"],
                    email=spec["email"],
                    password_hash=pw_hash,
                    role=spec["role"],
                    default_shift=spec["default_shift"],
                    created_at=spec["created_at"],
                )
            )
        else:
            if not existing_user.employee_id:
                existing_user.employee_id = spec["employee_id"]
            if not existing_user.default_shift:
                existing_user.default_shift = spec["default_shift"]
    session.flush()

    blank_emp_users = list(
        session.scalars(select(UserORM).where(UserORM.employee_id == "")).all()
    )
    for legacy_user in blank_emp_users:
        legacy_user.employee_id = f"USR-{legacy_user.id:03d}"
    if blank_emp_users:
        session.flush()

    existing_reports = session.scalar(select(func.count(MachineReportORM.id))) or 0
    if existing_reports == 0:
        seed_reports = [
            MachineReportORM(
                machine_id="LOOM-01",
                roll_code="ROLL-2026-001",
                issue_type="Track Alignment Drift",
                severity="Warning",
                defect_count=2,
                x_track_percent=52.0,
                status="Resolved",
                resolved_by="Bilal Ahmed",
                resolution_note="Re-tensioned warp guide #4 and cleared reed lint.",
                resolved_at="2026-12-04T11:15:00+00:00",
                created_at="2026-12-04T08:25:00+00:00",
            ),
            MachineReportORM(
                machine_id="LOOM-02",
                roll_code="ROLL-2026-003",
                issue_type="Oil Contamination",
                severity="Warning",
                defect_count=2,
                x_track_percent=None,
                status="Open",
                resolved_by=None,
                resolution_note=None,
                resolved_at=None,
                created_at="2026-12-05T09:14:00+00:00",
            ),
            MachineReportORM(
                machine_id="LOOM-03",
                roll_code="ROLL-2026-005",
                issue_type="Track Alignment Drift",
                severity="Critical",
                defect_count=5,
                x_track_percent=34.0,
                status="Open",
                resolved_by=None,
                resolution_note=None,
                resolved_at=None,
                created_at="2026-12-06T11:08:00+00:00",
            ),
            MachineReportORM(
                machine_id="LOOM-03",
                roll_code="ROLL-2026-005",
                issue_type="Grade-C Threshold Exceeded",
                severity="Critical",
                defect_count=5,
                x_track_percent=34.0,
                status="Open",
                resolved_by=None,
                resolution_note=None,
                resolved_at=None,
                created_at="2026-12-06T11:08:30+00:00",
            ),
        ]
        session.add_all(seed_reports)

    session.commit()

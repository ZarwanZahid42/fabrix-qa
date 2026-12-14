"""SQLAlchemy 2.0 ORM models for Manager users and fabric roll inspection records."""

from __future__ import annotations

from sqlalchemy import Boolean, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for FabriX-QA persistent SQLite entities."""


class UserORM(Base):
    """Authenticated Manager user with unique employee_id, email, and default shift."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(
        String(180), unique=True, index=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    default_shift: Mapped[str] = mapped_column(
        String(24), nullable=False, default="Shift A"
    )
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)


class InspectionRollORM(Base):
    """Relational table for persistent fabric roll inspection and ASTM D5430-13 grading records."""

    __tablename__ = "inspection_rolls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    roll_code: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    analysis_id: Mapped[str | None] = mapped_column(
        String(64), index=True, nullable=True
    )
    machine_id: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False, default="LOOM-01"
    )
    shift: Mapped[str] = mapped_column(
        String(24), index=True, nullable=False, default="Shift A"
    )
    inspected_by: Mapped[str] = mapped_column(String(120), nullable=False)
    media_type: Mapped[str] = mapped_column(String(16), nullable=False, default="image")
    grading_preset: Mapped[str] = mapped_column(String(32), nullable=False)
    total_frames: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    defect_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_roll_penalty_points: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    points_per_100_sq_yds: Mapped[float] = mapped_column(Float, nullable=False)
    clean_yield_percent: Mapped[float] = mapped_column(Float, nullable=False)
    grade: Mapped[str] = mapped_column(String(8), index=True, nullable=False)
    defect_counts_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    defect_breakdown_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="{}"
    )
    annotated_url: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    warnings_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    fabric_width_inches: Mapped[float] = mapped_column(
        Float, nullable=False, default=60.0
    )
    inspected_length_inches: Mapped[float] = mapped_column(
        Float, nullable=False, default=36.0
    )
    pixels_per_inch: Mapped[float] = mapped_column(
        Float, nullable=False, default=10.6667
    )
    calibration_source: Mapped[str] = mapped_column(
        String(32), nullable=False, default="assumed_demo"
    )
    calibration_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    track_alignment_warning: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    aligned_track_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    approval_status: Mapped[str] = mapped_column(
        String(24), index=True, nullable=False, default="pending"
    )
    decision_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    decision_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[str] = mapped_column(String(64), nullable=False)

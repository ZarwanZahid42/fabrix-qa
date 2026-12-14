"""SQLite SQLAlchemy engine, session factory, and test-isolation reconfiguration helpers."""

from __future__ import annotations

import os
import threading
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Base

BACKEND_DIR: Path = Path(__file__).resolve().parents[2]
DEFAULT_SQLITE_PATH: Path = BACKEND_DIR / "fabrix_qa.db"
DEFAULT_DATABASE_URL: str = os.environ.get(
    "FABRIX_DATABASE_URL",
    f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}",
)

_DB_LOCK = threading.RLock()
_CURRENT_URL: str = DEFAULT_DATABASE_URL
_ENGINE: Engine | None = None
_SESSION_FACTORY: sessionmaker[Session] | None = None
_INITIALIZED_URLS: set[str] = set()


def _build_engine(url: str) -> Engine:
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, future=True)


def get_database_url() -> str:
    """Return the currently configured SQLAlchemy database URL."""
    with _DB_LOCK:
        return _CURRENT_URL


def configure_database(database_url: str, *, seed: bool = True) -> None:
    """Switch the active SQLAlchemy engine (used in tests for isolated temp SQLite files)."""
    global _CURRENT_URL, _ENGINE, _SESSION_FACTORY
    with _DB_LOCK:
        if _ENGINE is not None:
            _ENGINE.dispose()
        _CURRENT_URL = database_url
        _ENGINE = _build_engine(database_url)
        _SESSION_FACTORY = sessionmaker(
            bind=_ENGINE, autoflush=False, autocommit=False, expire_on_commit=False
        )
        _INITIALIZED_URLS.discard(database_url)
        if seed:
            init_db_and_seed()


def dispose_database() -> None:
    """Dispose active SQLAlchemy connection pool cleanly (important on Windows temp files)."""
    global _ENGINE, _SESSION_FACTORY
    with _DB_LOCK:
        if _ENGINE is not None:
            _ENGINE.dispose()
        _ENGINE = None
        _SESSION_FACTORY = None
        _INITIALIZED_URLS.clear()


def _get_session_factory_unlocked() -> sessionmaker[Session]:
    global _ENGINE, _SESSION_FACTORY
    if _ENGINE is None or _SESSION_FACTORY is None:
        _ENGINE = _build_engine(_CURRENT_URL)
        _SESSION_FACTORY = sessionmaker(
            bind=_ENGINE, autoflush=False, autocommit=False, expire_on_commit=False
        )
    return _SESSION_FACTORY


def _ensure_sqlite_columns(engine: Engine) -> None:
    """Safely add newly introduced employee_id and shift columns on pre-existing SQLite files."""
    if not str(engine.url).startswith("sqlite"):
        return
    with engine.begin() as conn:
        user_cols = {
            str(row[1]) for row in conn.execute(text("PRAGMA table_info(users)"))
        }
        if user_cols and "employee_id" not in user_cols:
            conn.execute(
                text(
                    "ALTER TABLE users ADD COLUMN employee_id VARCHAR(32) NOT NULL DEFAULT ''"
                )
            )
        if user_cols and "default_shift" not in user_cols:
            conn.execute(
                text(
                    "ALTER TABLE users ADD COLUMN default_shift VARCHAR(24) NOT NULL DEFAULT 'Shift A'"
                )
            )
        roll_cols = {
            str(row[1])
            for row in conn.execute(text("PRAGMA table_info(inspection_rolls)"))
        }
        if roll_cols:
            roll_migrations = (
                ("media_type", "VARCHAR(16) NOT NULL DEFAULT 'image'"),
                ("defect_count", "INTEGER NOT NULL DEFAULT 0"),
                ("defect_breakdown_json", "TEXT NOT NULL DEFAULT '{}'"),
                ("annotated_url", "VARCHAR(255) NOT NULL DEFAULT ''"),
                ("warnings_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("fabric_width_inches", "FLOAT NOT NULL DEFAULT 60.0"),
                ("inspected_length_inches", "FLOAT NOT NULL DEFAULT 36.0"),
                ("pixels_per_inch", "FLOAT NOT NULL DEFAULT 10.6667"),
                ("calibration_source", "VARCHAR(32) NOT NULL DEFAULT 'assumed_demo'"),
                ("calibration_verified", "BOOLEAN NOT NULL DEFAULT 0"),
                ("aligned_track_x", "FLOAT"),
                ("approval_status", "VARCHAR(24) NOT NULL DEFAULT 'pending'"),
                ("decision_by", "VARCHAR(120)"),
                ("decision_at", "VARCHAR(64)"),
            )
            for col_name, col_def in roll_migrations:
                if col_name not in roll_cols:
                    conn.execute(
                        text(
                            f"ALTER TABLE inspection_rolls ADD COLUMN {col_name} {col_def}"
                        )
                    )
            conn.execute(
                text(
                    "UPDATE inspection_rolls SET approval_status = 'approved', "
                    "decision_by = COALESCE(decision_by, 'Auto-Approved (Grade A)') "
                    "WHERE grade = 'A' AND approval_status = 'pending' AND decision_at IS NULL"
                )
            )
        conn.execute(text("DROP TABLE IF EXISTS machine_reports"))


def init_db_and_seed() -> None:
    """Create SQLite tables if missing, ensure columns, and seed demo users and machine reports."""
    from app.db.seed import seed_initial_data

    with _DB_LOCK:
        factory = _get_session_factory_unlocked()
        assert _ENGINE is not None
        Base.metadata.create_all(bind=_ENGINE)
        _ensure_sqlite_columns(_ENGINE)
        with factory() as session:
            seed_initial_data(session)
        _INITIALIZED_URLS.add(_CURRENT_URL)


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Provide a transactional SQLAlchemy session, ensuring tables & seeds exist."""
    with _DB_LOCK:
        if _CURRENT_URL not in _INITIALIZED_URLS:
            init_db_and_seed()
        factory = _get_session_factory_unlocked()

    session = factory()
    try:
        yield session
    finally:
        session.close()


def get_db_session() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy Session."""
    with session_scope() as session:
        yield session

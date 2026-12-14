"""SQLite startup hook (no hardcoded demo user accounts or seeded maintenance records)."""

from __future__ import annotations

from sqlalchemy.orm import Session


def seed_initial_data(session: Session) -> None:
    """No-op startup hook; fresh Manager accounts register via POST /auth/signup."""
    _ = session

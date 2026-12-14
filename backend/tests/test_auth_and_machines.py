"""Tests for single-role Manager JWT auth (/auth/signup, /auth/login, /auth/me), empty DB, and removed routes."""

from __future__ import annotations

import shutil
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import database
from app.main import app
from app.services import analysis_service as service
from app.services import report_service

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_auth_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[None, None, None]:
    db_file = tmp_path / "auth_test.db"
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(service, "ARTIFACTS", artifacts_dir)
    report_service.reset_escalations()
    database.configure_database(f"sqlite:///{db_file.as_posix()}", seed=True)
    try:
        yield
    finally:
        database.dispose_database()
        shutil.rmtree(artifacts_dir, ignore_errors=True)


def test_fresh_manager_signup_login_me_and_empty_db() -> None:
    # Empty database starts with zero rolls and empty analytics
    hist_empty = client.get("/api/history")
    assert hist_empty.status_code == 200
    assert hist_empty.json()["total"] == 0
    assert hist_empty.json()["items"] == []

    analytics_empty = client.get("/api/analytics")
    assert analytics_empty.status_code == 200
    assert analytics_empty.json()["total_rolls_inspected"] == 0
    assert analytics_empty.json()["average_yield_percent"] == 0.0

    # No seeded demo accounts exist; old demo login is rejected
    bad_demo = client.post(
        "/api/auth/login",
        json={"identifier": "operator@fabrix.com", "password": "Password123!"},
    )
    assert bad_demo.status_code == 401

    # Missing Bearer token on /auth/me is rejected with 401
    assert client.get("/api/auth/me").status_code == 401

    # Fresh Manager registers cleanly without role field
    signup_resp = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Zarwan Zahid",
            "employee_id": "mgr-101",
            "email": "zarwan@fabrix.com",
            "password": "StrongPassword123!",
            "shift": "Shift B",
        },
    )
    assert signup_resp.status_code == 201, signup_resp.text
    body = signup_resp.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["employee_id"] == "MGR-101"
    assert body["user"]["shift"] == "Shift B"
    assert "role" not in body["user"]

    # Login by employee_id works and embeds Shift C
    login_resp = client.post(
        "/auth/login",
        json={
            "identifier": "MGR-101",
            "password": "StrongPassword123!",
            "shift": "Shift C",
            "remember_shift": False,
        },
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]
    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["shift"] == "Shift C"


def test_removed_endpoints_return_404() -> None:
    assert client.get("/api/machines/summary").status_code == 404
    assert client.get("/api/machines/reports").status_code == 404
    assert client.get("/api/baseline/golden").status_code == 404
    assert client.get("/baseline/golden").status_code == 404
    assert (
        client.post("/api/report/certificate", json={"analysis_id": "x"}).status_code
        == 404
    )

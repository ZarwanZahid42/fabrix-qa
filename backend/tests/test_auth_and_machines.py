"""Tests for Module 7 JWT auth (/auth/signup, /auth/login, /auth/me), 3-role RBAC, and Machine Health & Maintenance APIs."""

from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.security import decode_access_token
from app.db import database
from app.main import app
from app.services import analysis_service as service
from app.services import baseline_service, report_service
from app.services.grading_engine import reset_threshold_configuration

client = TestClient(app)


def _swatch_png() -> bytes:
    grid = np.full((128, 128, 3), 182, dtype=np.uint8)
    grid[::8, :, :] = 142
    ok, encoded = cv2.imencode(".png", grid)
    assert ok
    return encoded.tobytes()


@pytest.fixture(autouse=True)
def _isolated_sqlite(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    reset_threshold_configuration()
    report_service.reset_escalations()
    monkeypatch.setattr(service, "ARTIFACTS", tmp_path / "artifacts")
    monkeypatch.setattr(
        baseline_service, "BASELINE_FILE", tmp_path / "golden_baseline.json"
    )
    baseline_service.reset_golden_baseline_cache()
    db_file = tmp_path / "fabrix_qa.db"
    database.configure_database(f"sqlite:///{db_file.as_posix()}", seed=True)
    yield
    database.dispose_database()


def _login_bearer(
    identifier: str,
    password: str = "Password123!",
    *,
    shift: str = "Shift A",
    remember_shift: bool = True,
) -> dict[str, str]:
    res = client.post(
        "/auth/login",
        json={
            "identifier": identifier,
            "password": password,
            "shift": shift,
            "remember_shift": remember_shift,
        },
    )
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_seeded_demo_accounts_login_signup_and_auth_me() -> None:
    # All 3 seeded demo accounts authenticate by email OR case-insensitive employee_id + shift
    for email, emp_id, expected_role, chosen_shift in [
        ("operator@fabrix.com", "OP-101", "operator", "Shift A"),
        ("manager@fabrix.com", "MGR-01", "manager", "Shift B"),
        ("maintenance@fabrix.com", "MNT-04", "maintenance", "Shift C"),
    ]:
        # 1. Login via case-insensitive employee_id + chosen_shift
        by_badge = client.post(
            "/auth/login",
            json={
                "identifier": emp_id.lower(),
                "password": "Password123!",
                "shift": chosen_shift,
                "remember_shift": False,
            },
        )
        assert by_badge.status_code == 200
        body = by_badge.json()
        assert body["token_type"] == "bearer"
        assert len(body["access_token"]) > 30
        assert body["user"]["email"] == email
        assert body["user"]["employee_id"] == emp_id
        assert body["user"]["role"] == expected_role
        assert body["user"]["shift"] == chosen_shift

        # Verify signed JWT claims embed role, shift, employee_id, and remember_shift
        claims = decode_access_token(body["access_token"])
        assert claims["role"] == expected_role
        assert claims["shift"] == chosen_shift
        assert claims["employee_id"] == emp_id
        assert claims["remember_shift"] is False

        me_res = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {body['access_token']}"},
        )
        assert me_res.status_code == 200
        assert me_res.json()["user"]["role"] == expected_role
        assert me_res.json()["user"]["employee_id"] == emp_id
        assert me_res.json()["user"]["shift"] == chosen_shift

        # 2. Login via case-insensitive email
        by_email = client.post(
            "/auth/login",
            json={"identifier": email.upper(), "password": "Password123!"},
        )
        assert by_email.status_code == 200
        assert by_email.json()["user"]["employee_id"] == emp_id

    # Wrong password and unknown user/badge return 401
    assert (
        client.post(
            "/auth/login",
            json={"identifier": "MGR-01", "password": "WrongPassword!"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/auth/login",
            json={"identifier": "OP-999", "password": "Password123!"},
        ).status_code
        == 401
    )

    # /auth/me requires a valid Bearer JWT (401 without or tampered)
    assert client.get("/auth/me").status_code == 401
    assert (
        client.get(
            "/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}
        ).status_code
        == 401
    )

    # POST /auth/signup registers a new account with employee_id & shift and rejects duplicate email or employee_id with 409
    signup_res = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Zainab Loom Tech",
            "employee_id": "mnt-09",
            "email": "zainab.tech@fabrix.com",
            "password": "Password123!",
            "role": "maintenance",
            "shift": "Shift C",
        },
    )
    assert signup_res.status_code == 201
    signup_body = signup_res.json()
    assert signup_body["user"]["role"] == "maintenance"
    assert signup_body["user"]["employee_id"] == "MNT-09"
    assert signup_body["user"]["shift"] == "Shift C"

    dup_email = client.post(
        "/auth/signup",
        json={
            "full_name": "Duplicate Email User",
            "employee_id": "OP-205",
            "email": "zainab.tech@fabrix.com",
            "password": "Password123!",
            "role": "operator",
            "shift": "Shift A",
        },
    )
    assert dup_email.status_code == 409

    dup_badge = client.post(
        "/auth/signup",
        json={
            "full_name": "Duplicate Badge User",
            "employee_id": "op-101",
            "email": "new.operator@fabrix.com",
            "password": "Password123!",
            "role": "operator",
            "shift": "Shift B",
        },
    )
    assert dup_badge.status_code == 409

    bad_badge = client.post(
        "/auth/signup",
        json={
            "full_name": "Invalid Badge",
            "employee_id": "bad badge!",
            "email": "bad.badge@fabrix.com",
            "password": "Password123!",
            "role": "operator",
            "shift": "Shift A",
        },
    )
    assert bad_badge.status_code == 422


def test_strict_three_role_jwt_rbac_matrix(monkeypatch: pytest.MonkeyPatch) -> None:
    png = _swatch_png()

    def clean_pipeline(source: Path, directory: Path, media_type: str) -> dict:
        (directory / "annotated.png").write_bytes(source.read_bytes())
        return {"detections": [], "frames_processed": 1, "model_sha256": "f" * 64}

    monkeypatch.setattr(service, "run_pipeline", clean_pipeline)

    op_headers = _login_bearer("operator@fabrix.com")
    mgr_headers = _login_bearer("manager@fabrix.com")
    mnt_headers = _login_bearer("maintenance@fabrix.com")

    # 1. Operator permissions: can inspect (standard) and read analytics, blocked (403) from Export Strict, Golden Baseline, Grade-C ack, and Maintenance
    assert (
        client.post(
            "/api/analyze",
            files={"file": ("ok.png", png, "image/png")},
            data={"grading_preset": "standard", "machine_id": "LOOM-01"},
            headers=op_headers,
        ).status_code
        == 200
    )

    assert (
        client.post(
            "/api/analyze",
            files={"file": ("strict.png", png, "image/png")},
            data={"grading_preset": "export_strict"},
            headers=op_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/baseline/golden",
            files={"file": ("golden.png", png, "image/png")},
            headers=op_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/alerts/acknowledge", json={"grade": "C"}, headers=op_headers
        ).status_code
        == 403
    )
    assert client.get("/machines/summary", headers=op_headers).status_code == 403
    assert client.get("/machines/reports", headers=op_headers).status_code == 403
    assert (
        client.patch(
            "/machines/reports/2/resolve",
            json={"resolution_note": "Operator attempt"},
            headers=op_headers,
        ).status_code
        == 403
    )

    # 2. Maintenance permissions: can view & resolve machine reports, blocked (403) from running inspections or reading roll analytics
    assert client.get("/machines/summary", headers=mnt_headers).status_code == 200
    assert client.get("/machines/reports", headers=mnt_headers).status_code == 200
    assert (
        client.post(
            "/api/analyze",
            files={"file": ("mnt.png", png, "image/png")},
            headers=mnt_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/analyze-roll",
            files=[("files", ("mnt1.png", png, "image/png"))],
            headers=mnt_headers,
        ).status_code
        == 403
    )

    # 3. Manager permissions: full access across inspections (including Export Strict), Golden Baseline, analytics, and maintenance reports
    assert (
        client.post(
            "/api/analyze",
            files={"file": ("mgr.png", png, "image/png")},
            data={"grading_preset": "export_strict", "machine_id": "LOOM-02"},
            headers=mgr_headers,
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/baseline/golden",
            files={"file": ("golden.png", png, "image/png")},
            headers=mgr_headers,
        ).status_code
        == 200
    )
    assert client.get("/machines/summary", headers=mgr_headers).status_code == 200
    assert client.get("/machines/reports", headers=mgr_headers).status_code == 200


def test_auto_machine_defect_report_generation_and_resolution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    png = _swatch_png()
    op_headers = _login_bearer("operator@fabrix.com")
    mnt_headers = _login_bearer("maintenance@fabrix.com")

    # Initial machine health summary without fake seeded faults: 3 looms all Healthy, 0 Open alerts, 0 Resolved
    initial_summary = client.get("/machines/summary", headers=mnt_headers).json()
    assert initial_summary["active_looms_monitored"] == 3
    assert initial_summary["open_maintenance_alerts"] == 0
    assert initial_summary["resolved_issues_count"] == 0
    loom_statuses = {
        loom["machine_id"]: loom["status"] for loom in initial_summary["looms"]
    }
    assert loom_statuses == {
        "LOOM-01": "Healthy",
        "LOOM-02": "Healthy",
        "LOOM-03": "Healthy",
    }
    assert client.get("/machines/reports", headers=mnt_headers).json() == []

    # Run an inspection on LOOM-01 with two X-aligned >1 in holes -> triggers Grade C, Track Alignment Drift, and Repeated Hole Pattern on LOOM-01!
    def faulty_loom_pipeline(source: Path, directory: Path, media_type: str) -> dict:
        (directory / "annotated.png").write_bytes(source.read_bytes())
        return {
            "detections": [
                {"class_name": "hole", "confidence": 0.94, "xyxy": [20, 10, 68, 58]},
                {"class_name": "hole", "confidence": 0.91, "xyxy": [22, 70, 70, 118]},
            ],
            "frames_processed": 1,
            "model_sha256": "9" * 64,
        }

    monkeypatch.setattr(service, "run_pipeline", faulty_loom_pipeline)
    analyze_res = client.post(
        "/api/analyze",
        files={"file": ("loom01_fault.png", png, "image/png")},
        data={"grading_preset": "standard", "machine_id": "LOOM-01"},
        headers=op_headers,
    )
    assert analyze_res.status_code == 200
    new_roll_code = analyze_res.json()["roll_id"]
    assert analyze_res.json()["machine_id"] == "LOOM-01"
    assert analyze_res.json()["inspected_by"] == "Ayesha Tariq"

    # LOOM-01 now has Open auto-generated machine reports linked to new_roll_code
    open_loom01 = client.get(
        "/machines/reports?machine_id=LOOM-01&status=Open", headers=mnt_headers
    )
    assert open_loom01.status_code == 200
    loom01_reports = open_loom01.json()
    assert len(loom01_reports) >= 2
    assert all(r["roll_code"] == new_roll_code for r in loom01_reports)
    issue_types = {r["issue_type"] for r in loom01_reports}
    assert "Track Alignment Drift" in issue_types
    assert "Repeated Hole Pattern" in issue_types

    # Maintenance technician resolves each Open report on LOOM-01 with an audit note
    for rep in loom01_reports:
        resolved = client.patch(
            f"/machines/reports/{rep['id']}/resolve",
            json={
                "resolution_note": "Realigned LOOM-01 reed guide and replaced worn heald wire"
            },
            headers=mnt_headers,
        )
        assert resolved.status_code == 200
        res_body = resolved.json()
        assert res_body["status"] == "Resolved"
        assert res_body["resolved_by"] == "Bilal Ahmed"
        assert "Realigned LOOM-01" in res_body["resolution_note"]
        assert res_body["resolved_at"] is not None

    # After resolving all LOOM-01 open reports, LOOM-01 returns to Healthy!
    after_summary = client.get("/api/machines/summary", headers=mnt_headers).json()
    loom01_card = next(
        loom for loom in after_summary["looms"] if loom["machine_id"] == "LOOM-01"
    )
    assert loom01_card["status"] == "Healthy"
    assert loom01_card["open_reports_count"] == 0


def test_shift_tracking_embedded_in_jwt_and_roll_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    png = _swatch_png()

    def clean_pipeline(source: Path, directory: Path, media_type: str) -> dict:
        (directory / "annotated.png").write_bytes(source.read_bytes())
        return {"detections": [], "frames_processed": 1, "model_sha256": "7" * 64}

    monkeypatch.setattr(service, "run_pipeline", clean_pipeline)

    op_shift_c = _login_bearer("OP-101", shift="Shift C", remember_shift=False)
    single_res = client.post(
        "/api/analyze",
        files={"file": ("shift_c.png", png, "image/png")},
        data={"grading_preset": "standard", "machine_id": "LOOM-02"},
        headers=op_shift_c,
    )
    assert single_res.status_code == 200
    assert single_res.json()["shift"] == "Shift C"
    assert single_res.json()["machine_id"] == "LOOM-02"

    mgr_shift_b = _login_bearer("MGR-01", shift="Shift B")
    batch_res = client.post(
        "/analyze-roll",
        files=[
            ("files", ("b1.png", png, "image/png")),
            ("files", ("b2.png", png, "image/png")),
        ],
        data={"grading_preset": "export_strict", "machine_id": "LOOM-03"},
        headers=mgr_shift_b,
    )
    assert batch_res.status_code == 200
    assert batch_res.json()["shift"] == "Shift B"

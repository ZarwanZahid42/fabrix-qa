"""Tests for persistent roll history, recalculation sync, analytics consistency, and PDF removal."""

from __future__ import annotations

import base64
import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import database
from app.main import app
from app.services import analysis_service as service

client = TestClient(app)
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII="
)


@pytest.fixture()
def isolated_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[tuple[Path, Path]]:
    db_path = tmp_path / "history_test.db"
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(service, "ARTIFACTS", artifacts_dir)
    database.configure_database(f"sqlite:///{db_path.as_posix()}", seed=True)
    try:
        yield db_path, artifacts_dir
    finally:
        database.dispose_database()


def test_history_persists_across_analyze_recalculate_and_restart(
    monkeypatch: pytest.MonkeyPatch,
    isolated_env: tuple[Path, Path],
    caplog: pytest.LogCaptureFixture,
) -> None:
    db_path, artifacts_dir = isolated_env

    def fake_pipeline(_source: Path, directory: Path, _media_type: str) -> dict:
        (directory / "annotated.png").write_bytes(PNG)
        return {
            "detections": [
                {
                    "class_id": 0,
                    "class_name": "hole",
                    "confidence": 0.92,
                    "xyxy": [10.0, 10.0, 60.0, 60.0],
                },
                {
                    "class_id": 2,
                    "class_name": "stain",
                    "confidence": 0.88,
                    "xyxy": [120.0, 120.0, 140.0, 140.0],
                },
            ],
            "frames_processed": 1,
            "model_sha256": "a" * 64,
        }

    monkeypatch.setattr(service, "run_pipeline", fake_pipeline)
    resp = client.post(
        "/api/analyze",
        files={"file": ("swatch.png", PNG, "image/png")},
        headers={"X-User-Role": "operator"},
    )
    assert resp.status_code == 200, resp.text
    created = resp.json()
    analysis_id = created["analysis_id"]
    roll_id = created["roll_id"]
    assert created["defect_count"] == 2
    assert created["total_points"] > 0
    assert created["clean_yield_percent"] > 95.0
    assert created["calibration_source"] == "assumed_demo"
    assert created["calibration_verified"] is False

    # Simulate server restart by disposing and re-attaching to the same SQLite DB
    database.dispose_database()
    database.configure_database(f"sqlite:///{db_path.as_posix()}", seed=False)

    hist_resp = client.get("/api/history", headers={"X-User-Role": "operator"})
    assert hist_resp.status_code == 200, hist_resp.text
    hist_payload = hist_resp.json()
    assert hist_payload["total"] == 1
    assert hist_payload["items"][0]["analysis_id"] == analysis_id
    assert hist_payload["items"][0]["roll_id"] == roll_id
    assert hist_payload["items"][0]["defect_count"] == 2

    # Dismiss both detections via /api/recalculate-grade -> persisted record & analytics update
    with caplog.at_level(logging.INFO):
        recalc_resp = client.post(
            "/api/recalculate-grade",
            json={
                "analysis_id": analysis_id,
                "detections": [
                    {
                        "class_name": d["class_name"],
                        "confidence": d["confidence"],
                        "xyxy": d["xyxy"],
                        "frame_index": d.get("frame_index"),
                        "time_seconds": d.get("time_seconds"),
                    }
                    for d in created["detections"]
                ],
                "dismissed_indices": [0, 1],
                "grading_preset": "standard",
                "pixels_per_inch": created["pixels_per_inch"],
                "fabric_width_inches": created["fabric_width_inches"],
                "inspected_length_inches": created["inspected_length_inches"],
                "image_width": created["image_width"],
                "image_height": created["image_height"],
                "frames_processed": 1,
                "media_type": "image",
            },
            headers={"X-User-Role": "operator"},
        )
    assert recalc_resp.status_code == 200, recalc_resp.text

    detail_resp = client.get(
        f"/history/{analysis_id}", headers={"X-User-Role": "operator"}
    )
    assert detail_resp.status_code == 200, detail_resp.text
    detail = detail_resp.json()
    assert detail["total_points"] == 0
    assert detail["grade"] == "A"
    assert detail["defect_count"] == 0
    assert detail["clean_yield_percent"] == 100.0
    assert detail["defect_breakdown_by_class"] == {}
    assert (artifacts_dir / analysis_id / "response.json").is_file()

    # Analytics reflects updated recalculated result
    analytics_after = client.get(
        "/api/analytics", headers={"X-User-Role": "operator"}
    ).json()
    assert analytics_after["total_rolls_inspected"] == 1
    assert analytics_after["average_yield_percent"] == 100.0
    assert analytics_after["total_defects_detected"] == 0


def test_roll_batch_history_filters_analytics_and_pdf_disabled(
    monkeypatch: pytest.MonkeyPatch,
    isolated_env: tuple[Path, Path],
) -> None:
    _ = isolated_env

    def fake_pipeline(_source: Path, directory: Path, _media_type: str) -> dict:
        (directory / "annotated.png").write_bytes(PNG)
        return {
            "detections": [
                {
                    "class_id": 0,
                    "class_name": "hole",
                    "confidence": 0.94,
                    "xyxy": [20.0, 20.0, 110.0, 110.0],
                }
            ],
            "frames_processed": 1,
            "model_sha256": "b" * 64,
        }

    monkeypatch.setattr(service, "run_pipeline", fake_pipeline)
    roll_resp = client.post(
        "/analyze-roll",
        files=[
            ("files", ("frame1.png", PNG, "image/png")),
            ("files", ("frame2.png", PNG, "image/png")),
        ],
        headers={"X-User-Role": "manager"},
    )
    assert roll_resp.status_code == 200, roll_resp.text
    roll_data = roll_resp.json()
    analysis_id = roll_data["analysis_id"]
    roll_id = roll_data["roll_id"]

    # Filter by grade and search
    filtered = client.get(
        f"/api/history?grade={roll_data['grade']}&search={roll_id}",
        headers={"X-User-Role": "operator"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["frames_processed"] == 2
    assert filtered.json()["items"][0]["clean_yield_percent"] > 95.0

    # Analytics endpoint (both /api/analytics and /analytics)
    analytics_resp = client.get("/api/analytics", headers={"X-User-Role": "manager"})
    assert analytics_resp.status_code == 200, analytics_resp.text
    analytics = analytics_resp.json()
    assert analytics["total_rolls_inspected"] == 1
    assert analytics["total_frames_inspected"] == 2
    assert analytics["total_defects_detected"] == 2
    assert analytics["top_recurring_defect"] == "hole"
    assert len(analytics["yield_trend"]) == 1
    assert len(analytics["grade_distribution"]) == 3
    assert (
        client.get("/analytics", headers={"X-User-Role": "operator"}).status_code == 200
    )

    # PDF certificate generation is deferred to FYP 2 -> endpoints must NOT be exposed
    assert (
        client.post(
            "/api/report/certificate",
            json={"analysis_id": analysis_id},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/report/certificate",
            json={"analysis_id": analysis_id},
        ).status_code
        == 404
    )


def test_grade_based_approval_and_decline_workflow(
    monkeypatch: pytest.MonkeyPatch,
    isolated_env: tuple[Path, Path],
) -> None:
    """Grade A auto-approves; Grade B/C start pending and persist approve/decline decisions."""
    _db_path, _artifacts_dir = isolated_env

    # 1. Grade A (clean) -> auto-approved
    def fake_clean_pipeline(_source: Path, directory: Path, _media_type: str) -> dict:
        (directory / "annotated.png").write_bytes(PNG)
        return {"detections": [], "frames_processed": 1, "model_sha256": "a" * 64}

    monkeypatch.setattr(service, "run_pipeline", fake_clean_pipeline)
    resp_a = client.post(
        "/api/analyze",
        files={"file": ("clean.png", PNG, "image/png")},
        headers={"X-User-Role": "manager"},
    )
    assert resp_a.status_code == 200, resp_a.text
    data_a = resp_a.json()
    assert data_a["grade"] == "A"
    assert data_a["approval_status"] == "approved"

    # Declining Grade A is rejected
    decline_a = client.post(
        f"/api/history/{data_a['analysis_id']}/decision",
        json={"decision": "declined"},
        headers={"X-User-Role": "manager"},
    )
    assert decline_a.status_code == 422

    # 2. Grade C (defective) -> pending manager decision
    def fake_defect_pipeline(_source: Path, directory: Path, _media_type: str) -> dict:
        (directory / "annotated.png").write_bytes(PNG)
        return {
            "detections": [
                {
                    "class_id": 0,
                    "class_name": "hole",
                    "confidence": 0.94,
                    "xyxy": [20.0, 20.0, 120.0, 120.0],
                }
            ],
            "frames_processed": 1,
            "model_sha256": "b" * 64,
        }

    monkeypatch.setattr(service, "run_pipeline", fake_defect_pipeline)
    resp_c = client.post(
        "/api/analyze?inspected_length_inches=1.0",
        files={"file": ("defect.png", PNG, "image/png")},
        headers={"X-User-Role": "manager"},
    )
    assert resp_c.status_code == 200, resp_c.text
    data_c = resp_c.json()
    assert data_c["grade"] in ("B", "C")
    assert data_c["approval_status"] == "pending"

    # 3. Decline Grade B/C -> persisted on same record
    decline_c = client.post(
        f"/api/history/{data_c['analysis_id']}/decision",
        json={"decision": "declined"},
        headers={"X-User-Role": "manager"},
    )
    assert decline_c.status_code == 200, decline_c.text
    assert decline_c.json()["approval_status"] == "declined"

    detail_after_decline = client.get(
        f"/api/history/{data_c['analysis_id']}",
        headers={"X-User-Role": "manager"},
    )
    assert detail_after_decline.status_code == 200
    assert detail_after_decline.json()["approval_status"] == "declined"

    # 4. Approve Grade B/C -> updates same record without duplicates
    approve_c = client.post(
        f"/api/history/{data_c['analysis_id']}/decision",
        json={"decision": "approved"},
        headers={"X-User-Role": "manager"},
    )
    assert approve_c.status_code == 200, approve_c.text
    assert approve_c.json()["approval_status"] == "approved"

    history_list = client.get("/api/history", headers={"X-User-Role": "manager"})
    assert history_list.status_code == 200
    assert history_list.json()["total"] == 2

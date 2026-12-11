"""Tests for persistent roll history, yield analytics, and PDF Roll Quality Certificates."""

from __future__ import annotations

import base64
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

    # Dismiss both detections via /api/recalculate-grade -> persisted record updates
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


def test_roll_batch_history_filters_analytics_and_certificate_pdf(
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

    # Certificate PDF generation (/api/report/certificate and /report/certificate)
    cert_resp = client.post(
        "/api/report/certificate",
        json={
            "analysis_id": analysis_id,
            "operator_name": "Zarwan Zahid",
            "fabric_width_inches": 64.0,
        },
        headers={"X-User-Role": "manager"},
    )
    assert cert_resp.status_code == 200
    assert cert_resp.headers["content-type"].startswith("application/pdf")
    assert (
        f"FabriX-QA-Certificate-{roll_id}.pdf"
        in cert_resp.headers["content-disposition"]
    )
    assert cert_resp.content.startswith(b"%PDF-1.4")
    assert cert_resp.content.rstrip().endswith(b"%%EOF")
    assert roll_id.encode("ascii") in cert_resp.content
    assert b"ASTM D5430-13" in cert_resp.content

    cert_root_resp = client.post(
        "/report/certificate",
        json={"analysis_id": analysis_id},
        headers={"X-User-Role": "operator"},
    )
    assert cert_root_resp.status_code == 200
    assert cert_root_resp.content.startswith(b"%PDF-1.4")

    # Unknown ID returns 404
    assert (
        client.post(
            "/api/report/certificate",
            json={"analysis_id": "0" * 32},
            headers={"X-User-Role": "operator"},
        ).status_code
        == 404
    )

    # Maintenance role cannot access inspection history, analytics, or certificates
    assert (
        client.get("/api/history", headers={"X-User-Role": "maintenance"}).status_code
        == 403
    )
    assert (
        client.get("/api/analytics", headers={"X-User-Role": "maintenance"}).status_code
        == 403
    )
    assert (
        client.post(
            "/api/report/certificate",
            json={"analysis_id": analysis_id},
            headers={"X-User-Role": "maintenance"},
        ).status_code
        == 403
    )

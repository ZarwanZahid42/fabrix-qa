"""Fast API-contract tests plus opt-in, real-weight image/video integration tests."""

import base64
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import analysis_service as service

client = TestClient(app)
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII="
)


def test_analyze_contract_and_media_scope(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(service, "ARTIFACTS", tmp_path)

    def fixture_pipeline(source: Path, directory: Path, media_type: str) -> dict:
        assert source.read_bytes() == PNG and media_type == "image"
        (directory / "annotated.png").write_bytes(PNG)
        return {
            "detections": [
                {
                    "class_name": "hole",
                    "class_id": 0,
                    "confidence": 0.9,
                    "xyxy": [1, 2, 10, 20],
                }
            ],
            "frames_processed": 1,
            "model_sha256": "a" * 64,
        }

    monkeypatch.setattr(service, "run_pipeline", fixture_pipeline)
    response = client.post(
        "/api/analyze", files={"file": ("../../sample.png", PNG, "image/png")}
    )
    assert response.status_code == 200
    result = response.json()
    assert (result["total_points"], result["grade"], result["defect_count"]) == (
        4,
        "A",
        1,
    )
    assert result["detections"][0]["penalty_points"] == 4
    assert result["provisional"] is True
    assert client.get(result["annotated_url"]).content == PNG
    assert (
        client.get(f"/api/results/{result['analysis_id']}/input.png").status_code == 404
    )
    assert client.get("/api/results/not-an-id/annotated.png").status_code == 404
    assert (tmp_path / result["analysis_id"] / "input.png").is_file()


def test_upload_validation_and_busy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(service, "ARTIFACTS", tmp_path)
    assert client.post("/api/analyze").status_code == 422
    assert (
        client.post("/api/analyze", files={"file": ("x.exe", b"abc")}).status_code
        == 415
    )
    assert (
        client.post("/api/analyze", files={"file": ("x.png", b"")}).status_code == 422
    )
    monkeypatch.setattr(service, "MAX_UPLOAD_BYTES", 2)
    assert (
        client.post("/api/analyze", files={"file": ("x.png", b"abc")}).status_code
        == 413
    )
    service.LOCK.acquire()
    try:
        assert (
            client.post("/api/analyze", files={"file": ("x.png", PNG)}).status_code
            == 409
        )
    finally:
        service.LOCK.release()


def test_cors_allowlist() -> None:
    allowed = client.options(
        "/api/analyze",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    denied = client.options(
        "/api/analyze",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in denied.headers


@pytest.mark.skipif(
    os.environ.get("FABRIX_REAL_TESTS") != "1",
    reason="Opt-in: requires local AI venv, weights and real sample data (not committed)",
)
@pytest.mark.parametrize(
    "relative,media_type",
    [
        (
            "ai/datasets/processed/images/val/tilda_400_3bbae27482699754e661.jpg",
            "image",
        ),
        ("artifacts/inference_v2/real_validation_slideshow.avi", "video"),
    ],
)
def test_real_pipeline(relative: str, media_type: str) -> None:
    source = service.ROOT / relative
    assert source.is_file(), f"Prepare real smoke input: {source}"
    with source.open("rb") as stream:
        response = client.post("/api/analyze", files={"file": (source.name, stream)})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["media_type"] == media_type
    assert result["defect_count"] > 0
    assert result["total_points"] == sum(
        d["penalty_points"] for d in result["detections"]
    )
    assert (
        result["model_sha256"]
        == "d13aa10c5d724a8e5b431855ff241b4bd3dbf4ce17fb1f26cdb95e1939b8e376"
    )
    assert result["provisional"]
    if media_type == "image":
        assert any(
            d["class_name"] == "stain" and d["confidence"] > 0.8
            for d in result["detections"]
        )
        assert result["total_points"] == 2 and result["grade"] == "A"
    else:
        assert result["frames_processed"] == 28
        assert all(d["frame_index"] is not None for d in result["detections"])
    media = client.get(result["annotated_url"])
    assert media.status_code == 200 and len(media.content) > 1000


@pytest.mark.skipif(
    os.environ.get("FABRIX_REAL_TESTS") != "1",
    reason="Opt-in: requires local AI environment and weights",
)
def test_real_worker_rejects_corrupt_image() -> None:
    response = client.post(
        "/api/analyze", files={"file": ("invalid.jpg", b"not an image", "image/jpeg")}
    )
    assert response.status_code == 422
    assert response.json() == {
        "detail": "Image is corrupt, unsupported or exceeds safe decode limits"
    }

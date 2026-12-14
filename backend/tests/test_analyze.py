"""FastAPI contract, ASTM recalculation, Golden Sample OpenCV, RBAC, and warm-worker tests."""

import base64
import logging
import os
import sys
import textwrap
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.db import database
from app.main import app
from app.services import analysis_service as service
from app.services import (
    baseline_service,
    preprocessing_service,
    report_service,
)
from app.services.grading_engine import reset_threshold_configuration

client = TestClient(app)
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII="
)

FAKE_WORKER_SCRIPT = textwrap.dedent("""
    import json
    import os
    from pathlib import Path
    import sys
    import time

    state_file = Path(sys.argv[1])
    mode = sys.argv[2]
    png_bytes = bytes.fromhex(sys.argv[3])

    count = int(state_file.read_text()) + 1 if state_file.is_file() else 1
    state_file.write_text(str(count))

    if mode == "fail_startup_always":
        sys.stderr.write(
            "OSError: [WinError 4551] An Application Control policy has blocked this file.\\n"
        )
        sys.stderr.flush()
        raise SystemExit(1)

    if mode == "fail_startup_once" and count == 1:
        sys.stderr.write("Transient DLL block on attempt 1\\n")
        sys.stderr.flush()
        raise SystemExit(1)

    sys.stdout.write(
        json.dumps({"status": "ready", "pid": os.getpid(), "model_sha256": "c" * 64})
        + "\\n"
    )
    sys.stdout.flush()

    job_num = 0
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        job = json.loads(line)
        if job.get("command") == "shutdown":
            sys.stdout.write(json.dumps({"status": "bye"}) + "\\n")
            sys.stdout.flush()
            raise SystemExit(0)
        job_num += 1
        req_id = job["request_id"]
        source = Path(job["source"])
        directory = Path(job["directory"])

        if mode == "crash_second_job_first_worker" and count == 1 and job_num == 2:
            sys.stderr.write("Simulated worker crash mid-job\\n")
            sys.stderr.flush()
            os._exit(1)

        raw_bytes = source.read_bytes()
        if raw_bytes == b"HANG":
            time.sleep(5.0)
            continue

        if raw_bytes == b"INTERNAL_ERR":
            sys.stdout.write(
                json.dumps(
                    {
                        "request_id": req_id,
                        "status": "internal_error",
                        "error_type": "ValueError",
                    }
                )
                + "\\n"
            )
            sys.stdout.flush()
            continue

        if raw_bytes == b"BAD_INPUT":
            sys.stdout.write(
                json.dumps(
                    {
                        "request_id": req_id,
                        "status": "input_error",
                        "detail": "Image is corrupt, unsupported or exceeds safe decode limits",
                    }
                )
                + "\\n"
            )
            sys.stdout.flush()
            continue

        (directory / "annotated.png").write_bytes(png_bytes)
        sys.stdout.write(
            json.dumps(
                {
                    "request_id": req_id,
                    "status": "ok",
                    "result": {
                        "detections": [
                            {
                                "class_name": "stain",
                                "class_id": 2,
                                "confidence": 0.88,
                                "xyxy": [0.0, 0.0, 1.0, 1.0],
                            }
                        ],
                        "frames_processed": 1,
                        "model_sha256": "c" * 64,
                        "worker_pid": os.getpid(),
                    },
                }
            )
            + "\\n"
        )
        sys.stdout.flush()
    """)


def _configure_fake_worker(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mode: str = "normal"
) -> Path:
    service.shutdown_worker()
    script = tmp_path / "fake_worker.py"
    state = tmp_path / f"worker_starts_{mode}.txt"
    script.write_text(FAKE_WORKER_SCRIPT, encoding="utf-8")
    artifacts = tmp_path / "artifacts"
    monkeypatch.setattr(service, "ARTIFACTS", artifacts)
    monkeypatch.setattr(service, "STARTUP_BACKOFF_SECONDS", (0.01, 0.02))
    monkeypatch.setattr(
        service,
        "worker_command",
        lambda: [sys.executable, str(script), str(state), mode, PNG.hex()],
    )
    return state


def _encode_png(array: np.ndarray) -> bytes:
    ok, encoded = cv2.imencode(".png", array)
    assert ok
    return encoded.tobytes()


def _woven_swatch_png(pitch: int = 8, contrast: int = 45, base: int = 180) -> bytes:
    """Create a synthetic grayscale weave pattern for deterministic OpenCV texture tests."""
    grid = np.full((128, 128, 3), base, dtype=np.uint8)
    grid[::pitch, :, :] = max(0, base - contrast)
    grid[:, ::pitch, :] = min(255, base + contrast)
    return _encode_png(grid)


@pytest.fixture(autouse=True)
def _isolated_state(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    reset_threshold_configuration()
    report_service.reset_escalations()
    monkeypatch.setattr(
        baseline_service, "BASELINE_FILE", tmp_path / "golden_baseline.json"
    )
    baseline_service.reset_golden_baseline_cache()
    db_file = tmp_path / "fabrix_qa.db"
    database.configure_database(f"sqlite:///{db_file.as_posix()}", seed=True)
    yield
    database.dispose_database()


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
                    # 40x40 px at 25.4 px/in -> 1.57 in (> 1.0 in hole -> 4 ASTM points)
                    "xyxy": [10, 10, 50, 50],
                },
                {
                    "class_name": "stain",
                    "class_id": 2,
                    "confidence": 0.34,
                    # Low confidence (< 0.45) -> needs_review=True; 25 px -> 0.98 in -> 1 pt
                    "xyxy": [12, 180, 37, 205],
                },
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

    # Raw points = 4 + 1 = 5, capped at max 4 points per single frame!
    assert result["raw_total_points"] == 5
    assert result["capped_penalty_points"] == 4
    assert result["total_points"] == 4
    assert result["grade"] == "A"
    assert result["defect_count"] == 2
    assert result["grading_standard"] == "ASTM D5430-13"
    assert result["grading_preset"] == "standard"
    assert result["policy"] == "demo-v1"
    assert result["provisional"] is True
    assert result["detections"][0]["penalty_points"] == 4
    assert result["detections"][0]["needs_review"] is False
    assert result["detections"][1]["penalty_points"] == 1
    assert result["detections"][1]["needs_review"] is True
    assert result["needs_review_count"] == 1
    # Both defects share X-track ~25-30 px on 640 px reference -> track alignment warning
    assert result["track_alignment_warning"] is True
    assert result["latency_ms"] > 0

    assert client.get(result["annotated_url"]).content == PNG
    assert (
        client.get(f"/api/results/{result['analysis_id']}/input.png").status_code == 404
    )
    assert client.get("/api/results/not-an-id/annotated.png").status_code == 404
    assert (tmp_path / result["analysis_id"] / "input.png").is_file()


def test_recalculate_grade_endpoint_and_presets() -> None:
    payload = {
        "detections": [
            {"class_name": "hole", "confidence": 0.91, "xyxy": [10, 10, 80, 80]},
            {"class_name": "stain", "confidence": 0.80, "xyxy": [200, 50, 320, 140]},
        ],
        "dismissed_indices": [],
        "grading_preset": "standard",
        "pixels_per_inch": 25.4,
        "fabric_width_inches": 60.0,
        "inspected_length_inches": 15.0,
    }
    # Capped at 4 pts -> (4 * 3600) / (15 * 60) = 16.0 pts/100 sq yds -> Grade A (standard), Grade B (export_strict)
    std_res = client.post("/recalculate-grade", json=payload)
    assert std_res.status_code == 200
    assert std_res.json()["points_per_100_sq_yds"] == 16.0
    assert std_res.json()["grade"] == "A"

    # Operator is blocked (403) from switching to Export Strict preset
    strict_denied = client.post(
        "/api/recalculate-grade?grading_preset=export_strict", json=payload
    )
    assert strict_denied.status_code == 403

    strict_res = client.post(
        "/api/recalculate-grade?grading_preset=export_strict",
        json=payload,
        headers={"X-User-Role": "manager"},
    )
    assert strict_res.status_code == 200
    assert strict_res.json()["grade"] == "B"

    # Dismissing the 4-pt hole (index 0) leaves only the 4.72-in stain (2 pts) -> 8.0 pts/100 sq yds -> Grade A even on export_strict
    after_dismiss = client.post(
        "/recalculate-grade",
        json={**payload, "grading_preset": "export_strict", "dismissed_indices": [0]},
        headers={"X-User-Role": "manager"},
    )
    assert after_dismiss.status_code == 200
    body = after_dismiss.json()
    assert body["capped_penalty_points"] == 2
    assert body["points_per_100_sq_yds"] == 8.0
    assert body["grade"] == "A"
    assert body["dismissed_count"] == 1


def test_golden_sample_baseline_and_weave_deviation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(service, "ARTIFACTS", tmp_path)
    golden_png = _woven_swatch_png(pitch=8, contrast=45, base=180)
    deviant_png = _encode_png(np.full((128, 128, 3), 20, dtype=np.uint8))

    # Initially unconfigured
    status_before = client.get("/baseline/golden")
    assert status_before.status_code == 200
    assert status_before.json()["configured"] is False

    # Operator is forbidden from registering Golden Sample
    denied = client.post(
        "/baseline/golden",
        files={"file": ("grade_a.png", golden_png, "image/png")},
        headers={"X-User-Role": "operator"},
    )
    assert denied.status_code == 403

    # Manager registers Golden Sample successfully
    registered = client.post(
        "/baseline/golden",
        files={"file": ("grade_a.png", golden_png, "image/png")},
        headers={"X-User-Role": "manager"},
    )
    assert registered.status_code == 200
    reg_body = registered.json()
    assert reg_body["configured"] is True
    assert reg_body["laplacian_variance"] > 0
    assert len(reg_body["grayscale_histogram"]) == 32

    def clean_pipeline(source: Path, directory: Path, media_type: str) -> dict:
        (directory / "annotated.png").write_bytes(source.read_bytes())
        return {"detections": [], "frames_processed": 1, "model_sha256": "b" * 64}

    monkeypatch.setattr(service, "run_pipeline", clean_pipeline)

    # Identical weave -> ~100% similarity, weave_deviation_flag=False, and valid OpenCV preprocessed_image
    same_check = client.post(
        "/api/analyze", files={"file": ("swatch_ok.png", golden_png, "image/png")}
    )
    assert same_check.status_code == 200
    assert same_check.json()["baseline_configured"] is True
    assert same_check.json()["baseline_similarity_score"] == 100.0
    assert same_check.json()["weave_deviation_flag"] is False
    assert same_check.json()["preprocessed_image"].startswith("data:image/png;base64,")

    # Strongly deviating dark smooth surface -> low similarity, weave_deviation_flag=True
    dev_check = client.post(
        "/api/analyze", files={"file": ("swatch_bad.png", deviant_png, "image/png")}
    )
    assert dev_check.status_code == 200
    assert dev_check.json()["baseline_similarity_score"] < 60.0
    assert dev_check.json()["weave_deviation_flag"] is True


def test_rbac_enforcement_header_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(service, "ARTIFACTS", tmp_path)

    # Unknown role rejected with 403
    bad_role = client.get("/grading/thresholds", headers={"X-User-Role": "guest"})
    assert bad_role.status_code == 403

    # Operator blocked from acknowledging Grade-C escalations & overriding thresholds
    assert client.post("/alerts/acknowledge", json={"grade": "C"}).status_code == 403
    assert (
        client.post(
            "/grading/thresholds",
            json={"preset": "standard", "grade_a_max": 18.0, "grade_b_max": 36.0},
            headers={"X-User-Role": "operator"},
        ).status_code
        == 403
    )

    # Manager succeeds on both privileged actions
    ack = client.post(
        "/alerts/acknowledge",
        json={"roll_id": "ROLL-77", "grade": "C", "points_per_100_sq_yds": 44.2},
        headers={"X-User-Role": "manager"},
    )
    assert ack.status_code == 200
    assert ack.json()["acknowledged_by_role"] == "manager"

    thresh = client.post(
        "/grading/thresholds",
        json={"preset": "standard", "grade_a_max": 18.0, "grade_b_max": 36.0},
        headers={"X-User-Role": "manager"},
    )
    assert thresh.status_code == 200
    assert thresh.json()["presets"]["standard"]["grade_a_max"] == 18.0


def test_upload_validation_and_busy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(service, "ARTIFACTS", tmp_path)
    assert service.LOCK_TIMEOUT_SECONDS == 15.0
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
    monkeypatch.setattr(service, "MAX_UPLOAD_BYTES", 25 * 1024 * 1024)
    monkeypatch.setattr(service, "LOCK_TIMEOUT_SECONDS", 0.05)
    service.LOCK.acquire()
    try:
        busy = client.post("/api/analyze", files={"file": ("x.png", PNG)})
        assert busy.status_code == 409
        assert "already in progress" in busy.json()["detail"].lower()
    finally:
        service.LOCK.release()


def test_repeated_sequential_20_and_concurrent_5_uploads_no_500s(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    starts_file = _configure_fake_worker(monkeypatch, tmp_path, mode="normal")
    try:
        for _ in range(20):
            resp = client.post(
                "/api/analyze", files={"file": ("same.png", PNG, "image/png")}
            )
            assert resp.status_code == 200, resp.text
            assert resp.json()["grade"] == "A"
        # All 20 sequential uploads reused the single warm worker process.
        assert int(starts_file.read_text()) == 1

        def post_once(_: int) -> int:
            local_client = TestClient(app)
            r = local_client.post(
                "/api/analyze", files={"file": ("same.png", PNG, "image/png")}
            )
            return r.status_code

        with ThreadPoolExecutor(max_workers=5) as pool:
            statuses = list(pool.map(post_once, range(5)))
        assert all(code != 500 for code in statuses), statuses
        assert statuses == [200, 200, 200, 200, 200]
        assert int(starts_file.read_text()) == 1
    finally:
        service.shutdown_worker()


def test_worker_crash_restart_timeout_and_error_classification(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    starts_file = _configure_fake_worker(
        monkeypatch, tmp_path, mode="crash_second_job_first_worker"
    )
    try:
        first = client.post("/api/analyze", files={"file": ("ok.png", PNG)})
        assert first.status_code == 200
        first_pid = service._WORKER.process.pid if service._WORKER else None
        assert first_pid is not None

        # Second job crashes worker #1 mid-flight; service restarts worker #2 and succeeds.
        second = client.post("/api/analyze", files={"file": ("ok.png", PNG)})
        assert second.status_code == 200, second.text
        second_pid = service._WORKER.process.pid if service._WORKER else None
        assert second_pid is not None and second_pid != first_pid
        assert int(starts_file.read_text()) == 2

        # External worker death while idle also auto-restarts on the next request.
        assert service._WORKER is not None
        service._WORKER.process.kill()
        service._WORKER.process.wait(timeout=2.0)
        third = client.post("/api/analyze", files={"file": ("ok.png", PNG)})
        assert third.status_code == 200
        assert int(starts_file.read_text()) == 3

        # User input error returns 422 without killing the warm worker.
        bad_in = client.post("/api/analyze", files={"file": ("x.png", b"BAD_INPUT")})
        assert bad_in.status_code == 422
        assert int(starts_file.read_text()) == 3

        # Internal inference error returns 500 with request_id and logs server-side.
        with caplog.at_level(logging.ERROR):
            internal = client.post(
                "/api/analyze", files={"file": ("x.png", b"INTERNAL_ERR")}
            )
        assert internal.status_code == 500
        detail = internal.json()["detail"]
        assert "request_id=" in detail
        req_id = detail.split("request_id=")[1].rstrip(")")
        assert len(req_id) == 32
        assert any(req_id in record.message for record in caplog.records)

        # Per-job timeout kills hung worker and next normal request starts a fresh worker.
        monkeypatch.setattr(service, "WORKER_JOB_TIMEOUT_SECONDS", 0.15)
        timed_out = client.post("/api/analyze", files={"file": ("x.png", b"HANG")})
        assert timed_out.status_code == 504
        recovered = client.post("/api/analyze", files={"file": ("ok.png", PNG)})
        assert recovered.status_code == 200
        assert int(starts_file.read_text()) == 4
    finally:
        service.shutdown_worker()


def test_startup_retries_distinguish_application_control_block(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    once_state = _configure_fake_worker(monkeypatch, tmp_path, mode="fail_startup_once")
    try:
        ok_resp = client.post("/api/analyze", files={"file": ("ok.png", PNG)})
        assert ok_resp.status_code == 200
        assert int(once_state.read_text()) == 2
    finally:
        service.shutdown_worker()

    fail_state = _configure_fake_worker(
        monkeypatch, tmp_path, mode="fail_startup_always"
    )
    try:
        blocked = client.post("/api/analyze", files={"file": ("ok.png", PNG)})
        assert blocked.status_code == 503
        detail = blocked.json()["detail"]
        assert "failed to start after 3 attempts" in detail
        assert "WinError 4551" in detail
        assert "request_id=" in detail
        assert int(fail_state.read_text()) == 3
    finally:
        service.shutdown_worker()


def test_lifespan_cleans_stale_artifacts_and_shuts_down_worker(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configure_fake_worker(monkeypatch, tmp_path, mode="normal")
    stale_dir = service.ARTIFACTS / ("1" * 32)
    fresh_dir = service.ARTIFACTS / ("2" * 32)
    keep_note = service.ARTIFACTS / "README.txt"
    stale_dir.mkdir(parents=True)
    fresh_dir.mkdir(parents=True)
    keep_note.write_text("keep", encoding="utf-8")
    old_ts = time.time() - (25 * 3600)
    os.utime(stale_dir, (old_ts, old_ts))

    with TestClient(app) as lifespan_client:
        assert not stale_dir.exists()
        assert fresh_dir.exists()
        assert keep_note.is_file()
        res = lifespan_client.post("/api/analyze", files={"file": ("ok.png", PNG)})
        assert res.status_code == 200
        worker_proc = service._WORKER.process if service._WORKER else None
        assert worker_proc is not None and worker_proc.poll() is None

    assert service._WORKER is None
    assert worker_proc.poll() is not None


def test_cors_allowlist() -> None:
    allowed = client.options(
        "/api/analyze",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, X-User-Role",
        },
    )
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    allow_headers = allowed.headers["access-control-allow-headers"].lower()
    assert "x-user-role" in allow_headers
    assert "authorization" in allow_headers
    denied = client.options(
        "/api/analyze",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in denied.headers


def test_preprocessed_image_generation_and_roi_overlay(tmp_path: Path) -> None:
    swatch = np.full((120, 160, 3), (40, 90, 190), dtype=np.uint8)
    swatch[::6, :, :] = (20, 60, 140)
    source = tmp_path / "swatch.png"
    source.write_bytes(_encode_png(swatch))

    data_url = preprocessing_service.generate_preprocessed_image_data_url(
        source, "image"
    )
    assert data_url is not None
    assert data_url.startswith("data:image/png;base64,")

    encoded_part = data_url.split(",", 1)[1]
    decoded = cv2.imdecode(
        np.frombuffer(base64.b64decode(encoded_part), dtype=np.uint8),
        cv2.IMREAD_COLOR,
    )
    assert decoded is not None
    assert decoded.shape == (120, 160, 3)

    # Center weave region is grayscale (B == G == R), while inset ROI border carries sage green (G > R)
    center_b, center_g, center_r = (int(v) for v in decoded[60, 80])
    assert center_b == center_g == center_r
    roi_y = round(120 * preprocessing_service.ROI_INSET_RATIO)
    border_b, border_g, border_r = (int(v) for v in decoded[roi_y, 80])
    assert border_g > border_r and border_g > border_b


def test_analyze_roll_batch_aggregation_and_recalculate(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(service, "ARTIFACTS", tmp_path)
    swatch_png = _woven_swatch_png(pitch=8, contrast=40, base=175)

    per_call_detections = [
        # Frame 0: two >1.0 in holes -> 4 + 4 = 8 raw pts, capped at 4 pts! First hole center x=42.5/128=0.332
        [
            {"class_name": "hole", "confidence": 0.94, "xyxy": [20, 15, 65, 60]},
            {"class_name": "hole", "confidence": 0.89, "xyxy": [78, 15, 120, 60]},
        ],
        # Frame 1: clean (0 defects)
        [],
        # Frame 2: one >1.0 in hole at center x=42.0/128=0.3281 -> aligns with Frame 0 hole along X-track!
        [
            {"class_name": "hole", "confidence": 0.91, "xyxy": [20, 50, 64, 94]},
        ],
    ]
    call_counter = {"idx": 0}

    def roll_pipeline(source: Path, directory: Path, media_type: str) -> dict:
        assert media_type == "image"
        idx = call_counter["idx"]
        call_counter["idx"] += 1
        (directory / "annotated.png").write_bytes(source.read_bytes())
        return {
            "detections": per_call_detections[idx],
            "frames_processed": 1,
            "model_sha256": "c" * 64,
        }

    monkeypatch.setattr(service, "run_pipeline", roll_pipeline)

    response = client.post(
        "/analyze-roll",
        files=[
            ("files", ("roll_f1.png", swatch_png, "image/png")),
            ("files", ("roll_f2.png", swatch_png, "image/png")),
            ("files", ("roll_f3.png", swatch_png, "image/png")),
        ],
        data={"grading_preset": "standard"},
        headers={"X-User-Role": "manager"},
    )
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["roll_id"].startswith("ROLL-")
    assert body["frames_processed"] == 3
    assert body["total_frames"] == 3
    assert body["clean_frames_count"] == 1
    assert body["clean_yield_percent"] == 88.1
    assert body["raw_total_points"] == 12
    assert body["total_roll_penalty_points"] == 8
    assert body["capped_penalty_points"] == 8
    assert body["track_alignment_warning"] is True
    assert len(body["frames"]) == 3

    assert [f["frame_points"] for f in body["frames"]] == [4, 0, 4]
    assert [f["raw_frame_points"] for f in body["frames"]] == [8, 0, 4]
    assert body["frames"][1]["frame_grade"] == "A"

    for frame in body["frames"]:
        assert frame["preprocessed_image"].startswith("data:image/png;base64,")
        assert frame["heatmap_image"].startswith("data:image/png;base64,")
        assert frame["original_image"].startswith("data:image/png;base64,")
        assert frame["latency_ms"] > 0
        assert client.get(frame["annotated_url"]).status_code == 200
        assert (
            client.get(f"/api/results/{frame['analysis_id']}/input.png").status_code
            == 404
        )

    # Dismissing Frame 2's hole (global detection index 2) restores Frame 2 to Grade A and clears cross-frame alignment
    recalc = client.post(
        "/recalculate-grade",
        json={
            "detections": body["detections"],
            "dismissed_indices": [2],
            "grading_preset": "standard",
            "pixels_per_inch": body["pixels_per_inch"],
            "fabric_width_inches": body["fabric_width_inches"],
            "frames_processed": 3,
            "frame_dimensions": [[128, 128], [128, 128], [128, 128]],
            "media_type": "image",
        },
    )
    assert recalc.status_code == 200
    rec_body = recalc.json()
    assert rec_body["total_roll_penalty_points"] == 4
    assert rec_body["clean_frames_count"] == 2
    assert rec_body["clean_yield_percent"] > body["clean_yield_percent"]
    assert rec_body["track_alignment_warning"] is False
    assert rec_body["frame_summaries"][2]["frame_points"] == 0
    assert rec_body["frame_summaries"][2]["frame_grade"] == "A"

    # Non-image file rejected on /api/analyze-roll with 415
    bad_roll = client.post(
        "/api/analyze-roll",
        files=[("files", ("clip.mp4", b"fakevideo", "video/mp4"))],
    )
    assert bad_roll.status_code == 415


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
    try:
        with source.open("rb") as stream:
            response = client.post(
                "/api/analyze", files={"file": (source.name, stream)}
            )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["media_type"] == media_type
        assert result["defect_count"] > 0
        assert result["raw_total_points"] == sum(
            d["penalty_points"] for d in result["detections"]
        )
        assert result["total_points"] <= result["raw_total_points"]
        assert (
            result["model_sha256"]
            == "113b67e74d79c849669061a791aedadfee6842b84f6659820680aa8460322453"
        )
        assert result["provisional"]
        if media_type == "image":
            assert any(
                d["class_name"] == "stain" and d["confidence"] > 0.8
                for d in result["detections"]
            )
            assert result["grade"] in {"A", "B", "C"}
        else:
            assert result["frames_processed"] == 28
            assert all(d["frame_index"] is not None for d in result["detections"])
        media = client.get(result["annotated_url"])
        assert media.status_code == 200 and len(media.content) > 1000
    finally:
        service.shutdown_worker()


@pytest.mark.skipif(
    os.environ.get("FABRIX_REAL_TESTS") != "1",
    reason="Opt-in: requires local AI environment and weights",
)
def test_real_worker_rejects_corrupt_image() -> None:
    try:
        response = client.post(
            "/api/analyze",
            files={"file": ("invalid.jpg", b"not an image", "image/jpeg")},
        )
        assert response.status_code == 422
        assert response.json() == {
            "detail": "Image is corrupt, unsupported or exceeds safe decode limits"
        }
    finally:
        service.shutdown_worker()


@pytest.mark.skipif(
    os.environ.get("FABRIX_REAL_TESTS") != "1",
    reason="Opt-in: requires local AI environment, weights and sample image",
)
def test_real_repeated_sequential_20_and_concurrent_5_uploads(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(service, "ARTIFACTS", tmp_path)
    source = (
        service.ROOT
        / "ai/datasets/processed/images/val/tilda_400_3bbae27482699754e661.jpg"
    )
    assert source.is_file(), f"Prepare real smoke input: {source}"
    payload = source.read_bytes()
    service.shutdown_worker()
    try:
        for _ in range(20):
            resp = client.post(
                "/api/analyze", files={"file": (source.name, payload, "image/jpeg")}
            )
            assert resp.status_code == 200, resp.text
        first_pid = service._WORKER.process.pid if service._WORKER else None
        assert first_pid is not None

        def post_real(_: int) -> int:
            return (
                TestClient(app)
                .post(
                    "/api/analyze", files={"file": (source.name, payload, "image/jpeg")}
                )
                .status_code
            )

        with ThreadPoolExecutor(max_workers=5) as pool:
            codes = list(pool.map(post_real, range(5)))
        assert all(code != 500 for code in codes), codes
        assert codes == [200, 200, 200, 200, 200]
        assert service._WORKER is not None and service._WORKER.process.pid == first_pid
    finally:
        service.shutdown_worker()

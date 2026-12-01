"""Fast API-contract tests, warm-worker resilience tests, and opt-in real tests."""

import base64
import logging
import os
import sys
import textwrap
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import analysis_service as service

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
    try:
        with source.open("rb") as stream:
            response = client.post(
                "/api/analyze", files={"file": (source.name, stream)}
            )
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

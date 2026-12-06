"""Deterministic boundary/video tests; real checkpoint checks use verify_detection."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np

from ai.inference.analyze_upload import serve_worker
from ai.inference.run_detection import (
    CLASS_NAMES,
    FabricDetector,
    InputValidationError,
    annotate,
    detect_image,
)
from edge.stream_handler import process_video


class StubDetector:
    """Test fixture only, not a substitute for real-weight verification."""

    def predict(self, frame):
        return [
            {
                "class_id": 0,
                "class_name": "hole",
                "confidence": 0.9,
                "xyxy": [10, 20, 40, 50],
            }
        ]

    def provenance(self):
        return {"model": "TEST FIXTURE"}


class DetectionTests(unittest.TestCase):
    def test_missing_weights_and_bad_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "best.pt"
            with self.assertRaises(FileNotFoundError):
                FabricDetector(path)
            path.write_bytes(b"fixture")
            with self.assertRaises(ValueError):
                FabricDetector(path, confidence=float("nan"))

    def test_wrong_checkpoint_taxonomy_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "best.pt"
            path.write_bytes(b"fixture")
            with patch(
                "ultralytics.YOLO",
                return_value=SimpleNamespace(task="detect", names={0: "person"}),
            ), self.assertRaises(ValueError):
                FabricDetector(path)

    def test_frame_boundaries_and_nonfinite_prediction(self):
        detector = FabricDetector.__new__(FabricDetector)
        detector.confidence, detector.iou, detector.device = 0.25, 0.7, "cpu"
        with self.assertRaises(ValueError):
            detector.predict(np.zeros((20, 20), np.uint8))

        class Data:
            def cpu(self):
                return self

            def tolist(self):
                return [[1, 2, 4, 5, float("nan"), 0]]

        detector.model = SimpleNamespace(
            predict=lambda **kwargs: [
                SimpleNamespace(boxes=SimpleNamespace(data=Data()))
            ]
        )
        with self.assertRaises(ValueError):
            detector.predict(np.zeros((20, 20, 3), np.uint8))

    def test_predict_enables_agnostic_nms(self):
        detector = FabricDetector.__new__(FabricDetector)
        detector.confidence, detector.iou, detector.device = 0.25, 0.7, "cpu"
        captured = {}

        def fake_predict(**kwargs):
            captured.update(kwargs)
            return [
                SimpleNamespace(
                    boxes=SimpleNamespace(
                        data=SimpleNamespace(cpu=lambda: SimpleNamespace(tolist=list))
                    )
                )
            ]

        detector.model = SimpleNamespace(predict=fake_predict)
        self.assertEqual(detector.predict(np.zeros((20, 20, 3), np.uint8)), [])
        self.assertIs(captured.get("agnostic_nms"), True)

    def test_overlay_and_image_no_overwrite(self):
        frame = np.zeros((64, 96, 3), np.uint8)
        self.assertTrue(np.array_equal(frame, annotate(frame, [])))
        self.assertTrue(annotate(frame, StubDetector().predict(frame)).any())
        self.assertFalse(frame.any())
        self.assertEqual(len(CLASS_NAMES), 9)
        with tempfile.TemporaryDirectory() as directory:
            source, output = Path(directory) / "in.png", Path(directory) / "out.png"
            cv2.imwrite(str(source), frame)
            report = detect_image(source, output, StubDetector())
            self.assertEqual(report["detections"][0]["class_name"], "hole")
            with self.assertRaises(FileExistsError):
                detect_image(source, output, StubDetector())

    def test_video_all_frames_timing_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = Path(directory) / "in.avi", Path(directory) / "out.avi"
            writer = cv2.VideoWriter(
                str(source), cv2.VideoWriter_fourcc(*"MJPG"), 5, (96, 64)
            )
            self.assertTrue(writer.isOpened())
            for _ in range(3):
                writer.write(np.zeros((64, 96, 3), np.uint8))
            writer.release()
            report = process_video(source, output, StubDetector())
            self.assertEqual(
                (report["frames"], report["fps"], report["boxes"]), (3, 5, 3)
            )
            self.assertEqual(len(Path(report["frame_log"]).read_text().splitlines()), 3)
            with self.assertRaises(FileExistsError):
                process_video(source, output, StubDetector())
            with self.assertRaises(FileNotFoundError):
                process_video(Path(directory) / "missing.avi", output, StubDetector())

    def test_box_boundary_clamp_within_tolerance_and_reject_beyond(self):
        detector = FabricDetector.__new__(FabricDetector)
        detector.confidence, detector.iou, detector.device = 0.25, 0.7, "cpu"
        frame = np.zeros((40, 50, 3), np.uint8)

        class ClampedData:
            def cpu(self):
                return self

            def tolist(self):
                return [[-5e-4, -1e-3, 50.0 + 9e-4, 40.0 + 1e-3, 0.85, 0.0]]

        detector.model = SimpleNamespace(
            predict=lambda **kwargs: [
                SimpleNamespace(boxes=SimpleNamespace(data=ClampedData()))
            ]
        )
        detections = detector.predict(frame)
        self.assertEqual(len(detections), 1)
        self.assertEqual(detections[0]["xyxy"], [0.0, 0.0, 50.0, 40.0])

        for bad_box in (
            [-1.1e-3, 1.0, 10.0, 10.0, 0.8, 0.0],
            [1.0, -2e-3, 10.0, 10.0, 0.8, 0.0],
            [1.0, 1.0, 50.0 + 1.5e-3, 10.0, 0.8, 0.0],
            [1.0, 1.0, 10.0, 40.0 + 2e-3, 0.8, 0.0],
            [-5e-4, 1.0, 0.0, 10.0, 0.8, 0.0],
        ):
            detector.model = SimpleNamespace(
                predict=lambda row=bad_box, **kwargs: [
                    SimpleNamespace(
                        boxes=SimpleNamespace(
                            data=SimpleNamespace(
                                cpu=lambda: SimpleNamespace(tolist=lambda: [row])
                            )
                        )
                    )
                ]
            )
            with self.assertRaises(ValueError) as ctx:
                detector.predict(frame)
            self.assertNotIsInstance(ctx.exception, InputValidationError)

    def test_worker_separates_input_validation_from_internal_errors(self):
        class WorkerStubDetector(StubDetector):
            sha256 = "f" * 64
            fail_on_job = False
            calls = 0

            def predict(self, frame):
                self.calls += 1
                if self.fail_on_job and self.calls > 1:
                    raise ValueError("Invalid class/confidence/original-frame box")
                return super().predict(frame)

        stub = WorkerStubDetector()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            valid_img = root / "valid.png"
            cv2.imwrite(str(valid_img), np.zeros((32, 32, 3), np.uint8))
            corrupt_img = root / "corrupt.png"
            corrupt_img.write_bytes(b"not an image")
            d1, d2, d3 = root / "j1", root / "j2", root / "j3"
            for d in (d1, d2, d3):
                d.mkdir()
            jobs = [
                json.dumps(
                    {
                        "request_id": "req-1",
                        "source": str(valid_img),
                        "directory": str(d1),
                        "media_type": "image",
                    }
                ),
                json.dumps(
                    {
                        "request_id": "req-2",
                        "source": str(corrupt_img),
                        "directory": str(d2),
                        "media_type": "image",
                    }
                ),
                json.dumps({"command": "shutdown"}),
            ]
            out, err = io.StringIO(), io.StringIO()
            rc = serve_worker(
                detector=stub,
                stdin=io.StringIO("\n".join(jobs) + "\n"),
                stdout=out,
                stderr=err,
            )
            self.assertEqual(rc, 0)
            lines = [json.loads(line) for line in out.getvalue().splitlines()]
            self.assertEqual(lines[0]["status"], "ready")
            self.assertEqual(lines[1]["status"], "ok")
            self.assertEqual(lines[2]["status"], "input_error")
            self.assertEqual(lines[3]["status"], "bye")

            stub.fail_on_job = True
            stub.calls = 0
            out2, err2 = io.StringIO(), io.StringIO()
            serve_worker(
                detector=stub,
                stdin=io.StringIO(
                    json.dumps(
                        {
                            "request_id": "req-3",
                            "source": str(valid_img),
                            "directory": str(d3),
                            "media_type": "image",
                        }
                    )
                    + "\n"
                ),
                stdout=out2,
                stderr=err2,
            )
            lines2 = [json.loads(line) for line in out2.getvalue().splitlines()]
            self.assertEqual(lines2[1]["status"], "internal_error")
            self.assertFalse((d3 / "error.json").exists())
            self.assertIn("req-3", (d3 / "error.log").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

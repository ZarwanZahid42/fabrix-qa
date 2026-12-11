"""Private local worker for FastAPI; supports persistent NDJSON --worker mode."""

import argparse
import contextlib
import json
import os
import sys
import traceback
from pathlib import Path
from typing import TextIO

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

from ai.inference.run_detection import (
    DEFAULT_WEIGHTS,
    FabricDetector,
    InputValidationError,
    detect_image,
)
from edge.stream_handler import process_video


def sanitize_input_message(message: str, source: Path, directory: Path) -> str:
    """Keep user-facing 422 messages free of local filesystem paths."""
    if str(source) in message or str(directory) in message:
        return "Media could not be decoded or processed; try another file"
    return message


def analyze(
    source: Path,
    directory: Path,
    media_type: str,
    detector: FabricDetector | None = None,
) -> dict:
    """Validate demo limits before inference and return bounded observation data."""
    if media_type == "image":
        try:
            with Image.open(source) as image:
                if image.width * image.height > 16_000_000:
                    raise InputValidationError(
                        "Image exceeds 16 megapixels; resize it before uploading"
                    )
                image.verify()
        except InputValidationError:
            raise
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
            raise InputValidationError(
                "Image is corrupt, unsupported or exceeds safe decode limits"
            ) from exc
    else:
        cap = cv2.VideoCapture(str(source))
        try:
            frames, fps = cap.get(cv2.CAP_PROP_FRAME_COUNT), cap.get(cv2.CAP_PROP_FPS)
            if (
                not cap.isOpened()
                or not 0 < frames <= 300
                or not fps > 0
                or frames / fps > 30
            ):
                raise InputValidationError(
                    "Use a decodable video of at most 30 seconds / 300 frames"
                )
            if (
                cap.get(cv2.CAP_PROP_FRAME_WIDTH) * cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
                > 1920 * 1080
            ):
                raise InputValidationError(
                    "Video exceeds the 1920x1080 pixel-budget demo limit"
                )
        finally:
            cap.release()
    active_detector = detector if detector is not None else FabricDetector()
    if media_type == "image":
        result = detect_image(source, directory / "annotated.png", active_detector)
        detections, frames = result["detections"], 1
    else:
        result = process_video(
            source,
            directory / "annotated.webm",
            active_detector,
            max_frames=300,
            max_pixels=1920 * 1080,
        )
        detections = []
        for line in Path(result["frame_log"]).read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            detections.extend(
                {
                    **d,
                    "frame_index": record["frame_index"],
                    "time_seconds": record["time_seconds"],
                }
                for d in record["detections"]
            )
        if len(detections) > 5000:
            raise InputValidationError(
                "More than 5000 observations; use a shorter video"
            )
        frames = result["frames"]
    return {
        "detections": detections,
        "frames_processed": frames,
        "model_sha256": active_detector.sha256,
    }


def _emit(stream: TextIO, payload: dict) -> None:
    stream.write(json.dumps(payload) + "\n")
    stream.flush()


def serve_worker(
    *,
    weights: Path = DEFAULT_WEIGHTS,
    detector: FabricDetector | None = None,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run a single-threaded persistent NDJSON worker over stdin/stdout."""
    in_stream = stdin if stdin is not None else sys.stdin
    proto_out = stdout if stdout is not None else sys.stdout
    err_stream = stderr if stderr is not None else sys.stderr
    with contextlib.redirect_stdout(err_stream):
        active_detector = (
            detector if detector is not None else FabricDetector(weights=weights)
        )
        # Eagerly trigger lazy torchvision/NMS imports during startup before signaling ready.
        active_detector.predict(np.zeros((64, 64, 3), dtype=np.uint8))
        _emit(
            proto_out,
            {
                "status": "ready",
                "pid": os.getpid(),
                "model_sha256": active_detector.sha256,
            },
        )
        for raw_line in in_stream:
            line = raw_line.strip()
            if not line:
                continue
            job = json.loads(line)
            if job.get("command") == "shutdown":
                _emit(proto_out, {"status": "bye"})
                return 0
            request_id = str(job.get("request_id", ""))
            source = Path(job["source"])
            directory = Path(job["directory"])
            media_type = str(job["media_type"])
            try:
                result = analyze(source, directory, media_type, active_detector)
            except InputValidationError as exc:
                detail = sanitize_input_message(str(exc), source, directory)
                (directory / "error.json").write_text(
                    json.dumps({"detail": detail}), encoding="utf-8"
                )
                _emit(
                    proto_out,
                    {
                        "request_id": request_id,
                        "status": "input_error",
                        "detail": detail,
                    },
                )
            except Exception as exc:  # noqa: BLE001
                tb = f"[request_id={request_id}]\n{traceback.format_exc()}"
                if directory.is_dir():
                    (directory / "error.log").write_text(tb, encoding="utf-8")
                err_stream.write(tb)
                err_stream.flush()
                _emit(
                    proto_out,
                    {
                        "request_id": request_id,
                        "status": "internal_error",
                        "error_type": type(exc).__name__,
                    },
                )
            else:
                (directory / "result.json").write_text(
                    json.dumps(result), encoding="utf-8"
                )
                _emit(
                    proto_out,
                    {"request_id": request_id, "status": "ok", "result": result},
                )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    parser.add_argument("source", nargs="?", type=Path)
    parser.add_argument("directory", nargs="?", type=Path)
    parser.add_argument("media_type", nargs="?", choices=["image", "video"])
    args = parser.parse_args()
    if args.worker:
        raise SystemExit(serve_worker(weights=args.weights))
    if args.source is None or args.directory is None or args.media_type is None:
        parser.error("source, directory, and media_type are required without --worker")
    try:
        result = analyze(args.source, args.directory, args.media_type)
    except InputValidationError as exc:
        message = sanitize_input_message(str(exc), args.source, args.directory)
        (args.directory / "error.json").write_text(
            json.dumps({"detail": message}), encoding="utf-8"
        )
        raise SystemExit(2) from exc
    (args.directory / "result.json").write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    main()

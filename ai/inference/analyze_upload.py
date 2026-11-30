"""Private local worker for FastAPI; real detection only, no network server/queue."""

import argparse
import json
from pathlib import Path

import cv2
from PIL import Image, UnidentifiedImageError

from ai.inference.run_detection import FabricDetector, detect_image
from edge.stream_handler import process_video


def analyze(source: Path, directory: Path, media_type: str) -> dict:
    """Validate demo limits before inference and return bounded observation data."""
    if media_type == "image":
        try:
            with Image.open(source) as image:
                if image.width * image.height > 16_000_000:
                    raise ValueError(
                        "Image exceeds 16 megapixels; resize it before uploading"
                    )
                image.verify()
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
            raise ValueError(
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
                raise ValueError(
                    "Use a decodable video of at most 30 seconds / 300 frames"
                )
            if (
                cap.get(cv2.CAP_PROP_FRAME_WIDTH) * cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
                > 1920 * 1080
            ):
                raise ValueError("Video exceeds the 1920x1080 pixel-budget demo limit")
        finally:
            cap.release()
    detector = FabricDetector()
    if media_type == "image":
        result = detect_image(source, directory / "annotated.png", detector)
        detections, frames = result["detections"], 1
    else:
        result = process_video(
            source,
            directory / "annotated.webm",
            detector,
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
            raise ValueError("More than 5000 observations; use a shorter video")
        frames = result["frames"]
    return {
        "detections": detections,
        "frames_processed": frames,
        "model_sha256": detector.sha256,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("media_type", choices=["image", "video"])
    args = parser.parse_args()
    try:
        result = analyze(args.source, args.directory, args.media_type)
    except ValueError as exc:
        message = str(exc)
        if str(args.source) in message or str(args.directory) in message:
            message = "Media could not be decoded or processed; try another file"
        (args.directory / "error.json").write_text(
            json.dumps({"detail": message}), encoding="utf-8"
        )
        raise SystemExit(2) from exc
    (args.directory / "result.json").write_text(json.dumps(result), encoding="utf-8")

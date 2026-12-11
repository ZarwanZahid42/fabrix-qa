"""Typed calibration, buyer-preset, and artifact defaults for ASTM D5430-13 grading."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS_DIR = ROOT / "artifacts/demo"

DEFAULT_PIXELS_PER_INCH: float = 25.4
DEFAULT_FABRIC_WIDTH_INCHES: float = 60.0
DEFAULT_FRAME_WIDTH_PX: int = 640
DEFAULT_FRAME_HEIGHT_PX: int = 640
LINEAR_YARD_INCHES: float = 36.0
MAX_POINTS_PER_FRAME: int = 4

LOW_CONFIDENCE_FLOOR: float = 0.25
LOW_CONFIDENCE_REVIEW_CEILING: float = 0.45
LOW_CONFIDENCE_REASON: str = "Low confidence detection — verify before penalizing"

TRACK_ALIGNMENT_TOLERANCE: float = 0.05
TRACK_ALIGNMENT_MESSAGE: str = (
    "Repeated defect alignment detected along X-track — inspect loom/needle alignment"
)

DEFAULT_PRESET_THRESHOLDS: dict[str, tuple[float, float]] = {
    "standard": (20.0, 40.0),
    "export_strict": (12.0, 28.0),
}

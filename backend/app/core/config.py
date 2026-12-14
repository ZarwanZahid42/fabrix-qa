"""Typed calibration, buyer-preset, and artifact defaults for ASTM D5430-13 grading."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS_DIR = ROOT / "artifacts/demo"

DEFAULT_FABRIC_WIDTH_INCHES: float = 60.0
DEFAULT_FRAME_WIDTH_PX: int = 640
DEFAULT_FRAME_HEIGHT_PX: int = 640
# Assumed demo scale: 640 px covering an assumed 60-inch roll width (~10.6667 px/in).
# Not physically verified until calibrated with a ruler/reference object in frame.
DEFAULT_PIXELS_PER_INCH: float = round(
    DEFAULT_FRAME_WIDTH_PX / DEFAULT_FABRIC_WIDTH_INCHES, 4
)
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

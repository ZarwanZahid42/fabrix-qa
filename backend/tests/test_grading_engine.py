"""Unit tests for the ASTM D5430-13 4-Point Digital Grading & Quality Analytics Engine."""

import pytest
from pydantic import ValidationError

from app.services.grading_engine import (
    evaluate_inspection,
    evaluate_roll_inspection,
    grade_roll,
    reset_threshold_configuration,
)


@pytest.fixture(autouse=True)
def _clean_thresholds() -> None:
    reset_threshold_configuration()


def make_box(
    class_name: str = "stain",
    *,
    width_in: float = 2.0,
    height_in: float = 1.0,
    x1_px: float = 40.0,
    y1_px: float = 40.0,
    ppi: float = 25.4,
    confidence: float = 0.85,
    frame_index: int | None = None,
) -> dict:
    return {
        "class_name": class_name,
        "confidence": confidence,
        "xyxy": [x1_px, y1_px, x1_px + width_in * ppi, y1_px + height_in * ppi],
        "frame_index": frame_index,
    }


@pytest.mark.parametrize(
    "class_name,size_in,expected_points",
    [
        ("weave_error", 1.5, 1),
        ("stain", 3.0, 1),
        ("stain", 3.1, 2),
        ("foreign_object", 6.0, 2),
        ("crease", 6.1, 3),
        ("pattern_break", 9.0, 3),
        ("edge_damage", 9.1, 4),
        # ASTM Hole Rule: <= 1.0 in -> 2 pts; > 1.0 in -> 4 pts
        ("hole", 0.5, 2),
        ("hole", 1.0, 2),
        ("hole", 1.05, 4),
    ],
)
def test_astm_defect_point_sizing_and_hole_rule(
    class_name: str, size_in: float, expected_points: int
) -> None:
    summary, scored, _ = evaluate_inspection(
        [make_box(class_name, width_in=size_in, height_in=0.5)],
        pixels_per_inch=25.4,
    )
    assert len(scored) == 1
    assert scored[0].penalty_points == expected_points
    assert summary.raw_total_points == expected_points


def test_max_four_points_per_frame_and_linear_yard_cap() -> None:
    # Single frame with three 4-point holes (12 raw points) must cap at 4 points
    single_frame = [
        make_box("hole", width_in=2.0, x1_px=20.0),
        make_box("hole", width_in=2.5, x1_px=150.0),
        make_box("edge_damage", width_in=10.0, x1_px=260.0),
    ]
    img_result = grade_roll(single_frame, pixels_per_inch=25.4)
    assert img_result.raw_total_points == 12
    assert img_result.capped_penalty_points == 4
    assert img_result.total_points == 4

    # Video with 3 distinct frames, each having 6 raw points -> 3 * 4 = 12 capped points
    multi_frame = [
        make_box("hole", width_in=2.0, frame_index=0),
        make_box("stain", width_in=4.0, frame_index=0),
        make_box("hole", width_in=2.0, frame_index=1),
        make_box("stain", width_in=4.0, frame_index=1),
        make_box("hole", width_in=2.0, frame_index=2),
        make_box("stain", width_in=4.0, frame_index=2),
    ]
    vid_result = grade_roll(
        multi_frame, frames_processed=5, media_type="video", pixels_per_inch=25.4
    )
    assert vid_result.raw_total_points == 18
    assert vid_result.capped_penalty_points == 12
    # Area-based Clean Yield %: 3 frames with 152.4*25.4=3870.96 px^2 each across 5 * 640*640 px^2
    assert vid_result.clean_yield_percent == 99.43

    # Linear-yard cap: 3 frames spaced 10 inches apart all fall in the first 36-inch yard -> capped at 4
    yard_capped, _, _ = evaluate_inspection(
        multi_frame,
        frames_processed=3,
        media_type="video",
        frame_step_inches=10.0,
    )
    assert yard_capped.capped_penalty_points == 4


@pytest.mark.parametrize(
    "length_in,expected_norm,expected_standard,expected_strict",
    [
        # capped = 4 pts, width = 60 in -> norm = (4 * 3600) / (length_in * 60) = 240 / length_in
        (24.0, 10.0, "A", "A"),  # 10.0 <= 12 (strict A) and <= 20 (standard A)
        (15.0, 16.0, "A", "B"),  # 16.0 <= 20 (standard A), 13-28 (strict B)
        (10.0, 24.0, "B", "B"),  # 24.0 in 21-40 (standard B) and 13-28 (strict B)
        (7.5, 32.0, "B", "C"),  # 32.0 <= 40 (standard B), > 28 (strict C)
        (5.0, 48.0, "C", "C"),  # 48.0 > 40 (standard C) and > 28 (strict C)
    ],
)
def test_100_sq_yds_normalization_and_buyer_presets(
    length_in: float,
    expected_norm: float,
    expected_standard: str,
    expected_strict: str,
) -> None:
    defects = [make_box("hole", width_in=2.0)]  # 4 points
    std = grade_roll(
        defects,
        grading_preset="standard",
        fabric_width_inches=60.0,
        inspected_length_inches=length_in,
    )
    strict = grade_roll(
        defects,
        grading_preset="export_strict",
        fabric_width_inches=60.0,
        inspected_length_inches=length_in,
    )
    assert std.points_per_100_sq_yds == expected_norm
    assert std.grade == expected_standard
    assert strict.points_per_100_sq_yds == expected_norm
    assert strict.grade == expected_strict


def test_confidence_weighted_verification_flag() -> None:
    summary, scored, _ = evaluate_inspection(
        [
            make_box("stain", width_in=2.0, confidence=0.31),
            make_box("stain", width_in=2.0, confidence=0.45),
            make_box("hole", width_in=0.8, confidence=0.92),
        ]
    )
    assert scored[0].needs_review is True
    assert (
        scored[0].review_reason == "Low confidence detection — verify before penalizing"
    )
    assert scored[1].needs_review is False
    assert scored[1].review_reason is None
    assert scored[2].needs_review is False
    assert summary.needs_review_count == 1


def test_track_alignment_warning_and_false_positive_dismissal() -> None:
    # Image width = 1000 px: x centers at 300 (0.30) and 340 (0.34) -> within +/-5%
    aligned_defects = [
        {"class_name": "weave_error", "confidence": 0.88, "xyxy": [280, 50, 320, 90]},
        {"class_name": "weave_error", "confidence": 0.82, "xyxy": [320, 300, 360, 340]},
        {"class_name": "stain", "confidence": 0.90, "xyxy": [800, 120, 860, 180]},
    ]
    summary, _, _ = evaluate_inspection(
        aligned_defects, image_width=1000, image_height=1000
    )
    assert summary.track_alignment_warning is True
    assert summary.track_alignment_message is not None
    assert "X-track" in summary.track_alignment_message
    assert summary.aligned_defect_count == 2

    # Dismissing observation index 1 leaves centers at 0.30 and 0.83 -> no alignment warning
    after_dismiss, active, dismissed = evaluate_inspection(
        aligned_defects,
        dismissed_indices={1},
        image_width=1000,
        image_height=1000,
    )
    assert len(active) == 2 and len(dismissed) == 1
    assert after_dismiss.track_alignment_warning is False
    assert after_dismiss.track_alignment_message is None


def test_clean_yield_single_image() -> None:
    assert grade_roll([]).clean_yield_percent == 100.0
    # 25.4x25.4 box in 640x640 image -> ~0.16% defective area -> ~99.84% Clean Yield
    single = grade_roll(
        [make_box("weave_error", width_in=1.0, height_in=1.0)], pixels_per_inch=25.4
    )
    assert single.clean_yield_percent == 99.84
    assert single.grade == "A"


def test_assumed_demo_calibration_consistency_and_ruler_calibration() -> None:
    from app.schemas.grading import ThresholdOverrideRequest
    from app.services.grading_engine import update_threshold_configuration

    # Default assumed demo calibration: 640 px covering 60 in -> 10.6667 px/in (unverified)
    default_res = grade_roll([], image_width=640, image_height=640)
    assert default_res.pixels_per_inch == 10.6667
    assert default_res.fabric_width_inches == 60.0
    assert default_res.calibration_source == "assumed_demo"
    assert default_res.calibration_verified is False

    # Ruler calibration via known physical reference in frame
    cfg = update_threshold_configuration(
        ThresholdOverrideRequest(
            preset="standard",
            grade_a_max=20.0,
            grade_b_max=40.0,
            reference_pixels=508.0,
            reference_inches=20.0,
        ),
        role="manager",
    )
    assert cfg.default_pixels_per_inch == 25.4
    assert cfg.calibration_source == "ruler_calibrated"
    assert cfg.calibration_verified is True
    calibrated_res = grade_roll([], image_width=640, image_height=640)
    assert calibrated_res.calibration_source == "ruler_calibrated"
    assert calibrated_res.calibration_verified is True


def test_multi_image_roll_evaluation_per_frame_cap_and_cross_frame_alignment() -> None:
    # 3 frames of 640 x 381 px at 25.4 px/in -> 15.0 in per frame, 45.0 in total roll length
    frame_dims = [(640, 381), (640, 381), (640, 381)]
    defects = [
        # Frame 0: two 4-pt holes -> 8 raw pts, capped at 4 pts; x center at ~165/640 = 0.2578
        make_box("hole", width_in=2.0, x1_px=140.0, frame_index=0),
        make_box("hole", width_in=2.0, x1_px=420.0, frame_index=0),
        # Frame 1: clean (0 defects)
        # Frame 2: 3-pt crease + 2-pt stain -> 5 raw pts, capped at 4 pts; stain aligns with Frame 0 hole X-track
        make_box("stain", width_in=4.0, x1_px=115.0, frame_index=2),
        make_box("crease", width_in=7.0, x1_px=360.0, frame_index=2),
    ]
    summary, _, _, frame_summaries = evaluate_roll_inspection(
        defects,
        grading_preset="standard",
        pixels_per_inch=25.4,
        fabric_width_inches=60.0,
        frames_processed=3,
        frame_dimensions=frame_dims,
        media_type="image",
    )
    assert summary.raw_total_points == 13
    assert summary.total_roll_penalty_points == 8
    assert summary.capped_penalty_points == 8
    assert summary.total_frames == 3
    assert summary.clean_frames_count == 1
    assert summary.clean_yield_percent > 95.0
    # (8 * 3600) / (45 * 60) = 10.67 pts / 100 sq. yds -> Grade A
    assert summary.points_per_100_sq_yds == 10.67
    assert summary.grade == "A"
    assert summary.track_alignment_warning is True
    assert [fs.frame_points for fs in frame_summaries] == [4, 0, 4]
    assert [fs.raw_frame_points for fs in frame_summaries] == [8, 0, 5]

    # Dismissing both defects on Frame 2 (indices 2 and 3) turns Frame 2 clean and clears cross-frame alignment
    after_dismiss, _, _, updated_frames = evaluate_roll_inspection(
        defects,
        dismissed_indices={2, 3},
        grading_preset="standard",
        pixels_per_inch=25.4,
        fabric_width_inches=60.0,
        frames_processed=3,
        frame_dimensions=frame_dims,
        media_type="image",
    )
    assert after_dismiss.total_roll_penalty_points == 4
    assert after_dismiss.clean_frames_count == 2
    assert after_dismiss.clean_yield_percent > summary.clean_yield_percent
    assert after_dismiss.track_alignment_warning is False
    assert updated_frames[2].frame_points == 0
    assert updated_frames[2].frame_grade == "A"


@pytest.mark.parametrize(
    "changes",
    [
        {"class_name": "invented"},
        {"confidence": float("nan")},
        {"xyxy": [1, 1, 1, 5]},
        {"xyxy": [-1, 0, 2, 2]},
        {"xyxy": [0, 0, float("inf"), 2]},
        {"confidence": 1.5},
    ],
)
def test_invalid_inputs_are_rejected(changes: dict) -> None:
    with pytest.raises(ValidationError):
        grade_roll([{**make_box(), **changes}])

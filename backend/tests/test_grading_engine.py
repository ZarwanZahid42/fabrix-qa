"""Golden cases for the explicitly provisional demo-v1 policy, not a textile standard."""

import pytest
from pydantic import ValidationError

from app.services.grading_engine import grade_roll


def defect(name: str = "weave_error", confidence: float = 0.8) -> dict:
    return {"class_name": name, "confidence": confidence, "xyxy": [1, 2, 10, 20]}


@pytest.mark.parametrize(
    "points,grade",
    [
        (0, "A"),
        (1, "A"),
        (4, "A"),
        (5, "B"),
        (9, "B"),
        (10, "C"),
        (19, "C"),
        (20, "D"),
        (25, "D"),
    ],
)
def test_exact_grade_boundaries(points: int, grade: str) -> None:
    result = grade_roll([defect()] * points)
    assert (result.total_points, result.grade, result.defect_count) == (
        points,
        grade,
        points,
    )
    assert result.provisional and result.policy == "demo-v1"


def test_severity_combination_and_breakdown() -> None:
    result = grade_roll(
        [defect("hole"), defect("stain"), defect("crease"), defect("hole")]
    )
    assert result.total_points == 11 and result.grade == "C"
    assert result.defect_breakdown_by_class["hole"].model_dump() == {
        "count": 2,
        "points": 8,
    }
    assert grade_roll([]).defect_breakdown_by_class == {}
    assert grade_roll([defect("aitex_unmapped")]).total_points == 3


def test_confidence_is_not_severity() -> None:
    assert (
        grade_roll([defect("hole", 0.26)]).total_points
        == grade_roll([defect("hole", 0.99)]).total_points
        == 4
    )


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
        grade_roll([{**defect(), **changes}])

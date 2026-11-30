"""PROVISIONAL demo grading, NOT an international four-point implementation.

No calibrated fabric length/width/defect sizes are available. These class-based
severity proxies and raw-total thresholds exist only to exercise the UI flow.
Confidence is model certainty, not physical severity. Repeated video observations
are counted repeatedly; this cannot certify the quality of a physical roll.
"""

from app.schemas.analysis import ClassBreakdown, Detection, GradingResult

# User-authorized placeholder severity: minor 1, moderate 2, unknown/review 3,
# severe 4. Class membership is a demo assumption, not textile-domain evidence.
POINTS = {
    "weave_error": 1,
    "crease": 1,
    "stain": 2,
    "foreign_object": 2,
    "pattern_break": 2,
    "aitex_unmapped": 3,
    "tilda_unmapped": 3,
    "hole": 4,
    "edge_damage": 4,
}
GRADE_LIMITS = ((4, "A"), (9, "B"), (19, "C"))


def grade_roll(defects: list[Detection | dict]) -> GradingResult:
    """Sum a supplied observation list; A 0–4, B 5–9, C 10–19, D 20+."""
    breakdown: dict[str, ClassBreakdown] = {}
    for value in defects:
        defect = (
            value if isinstance(value, Detection) else Detection.model_validate(value)
        )
        entry = breakdown.setdefault(
            defect.class_name, ClassBreakdown(count=0, points=0)
        )
        entry.count += 1
        entry.points += POINTS[defect.class_name]
    total = sum(entry.points for entry in breakdown.values())
    grade = next((grade for limit, grade in GRADE_LIMITS if total <= limit), "D")
    return GradingResult(
        total_points=total,
        grade=grade,
        defect_count=len(defects),
        defect_breakdown_by_class=breakdown,
    )

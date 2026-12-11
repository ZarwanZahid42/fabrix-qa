"""Official Roll Quality Certificate PDF generator and Grade-C escalation store."""

from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import HTTPException

from app.schemas.alert import (
    EscalationAcknowledgeRequest,
    EscalationAcknowledgeResponse,
)
from app.schemas.analysis import ClassBreakdown
from app.schemas.grading import CertificateRequest
from app.services import analysis_service, history_service

_ESCALATION_LOCK = threading.Lock()
_ESCALATIONS: list[EscalationAcknowledgeResponse] = []


def reset_escalations() -> None:
    """Clear in-memory escalation audit log (used in tests)."""
    with _ESCALATION_LOCK:
        _ESCALATIONS.clear()


def acknowledge_escalation(
    payload: EscalationAcknowledgeRequest,
    role: Literal["manager"] = "manager",
) -> EscalationAcknowledgeResponse:
    """Record a manager-authorized Grade-C escalation acknowledgement."""
    entry = EscalationAcknowledgeResponse(
        escalation_id=uuid.uuid4().hex,
        analysis_id=payload.analysis_id,
        roll_id=payload.roll_id,
        grade=payload.grade,
        points_per_100_sq_yds=payload.points_per_100_sq_yds,
        acknowledged_by_role=role,
        manager_name=payload.manager_name,
        action_taken=payload.action_taken
        or "Grade-C escalation reviewed and acknowledged",
        acknowledged_at=datetime.now(UTC).isoformat(),
    )
    with _ESCALATION_LOCK:
        _ESCALATIONS.append(entry)
    return entry


def list_escalations() -> list[EscalationAcknowledgeResponse]:
    """Return recorded Grade-C escalation acknowledgements."""
    with _ESCALATION_LOCK:
        return list(_ESCALATIONS)


def _pdf_escape(text: str) -> str:
    """Escape ASCII text for a PDF literal string."""
    ascii_safe = text.encode("ascii", errors="replace").decode("ascii")
    return ascii_safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_text(text: str, max_chars: int = 86) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= max_chars:
            current = f"{current} {word}"
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _build_pdf_document(commands: list[str]) -> bytes:
    """Assemble a valid single-page PDF 1.4 binary using Helvetica / Helvetica-Bold."""
    content_stream = "\n".join(commands).encode("ascii", errors="replace")

    objects: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n",
        (
            f"6 0 obj\n<< /Length {len(content_stream)} >>\nstream\n".encode("ascii")
            + content_stream
            + b"\nendstream\nendobj\n"
        ),
    ]

    header = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"
    offsets: list[int] = [0]
    body = bytearray()
    cursor = len(header)
    for obj in objects:
        offsets.append(cursor)
        body.extend(obj)
        cursor += len(obj)

    xref_start = cursor
    xref_lines = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii")]
    for offset in offsets[1:]:
        xref_lines.append(f"{offset:010d} 00000 n \n".encode("ascii"))

    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_start}\n%%EOF\n"
    ).encode("ascii")

    return header + bytes(body) + b"".join(xref_lines) + trailer


def _load_certificate_source(
    analysis_id: str,
    *,
    artifacts_root: Path | None = None,
) -> dict:
    """Load roll data from SQLite history first, falling back to artifacts response.json."""
    try:
        detail = history_service.get_roll_history_detail(
            analysis_id, artifacts_root=artifacts_root
        )
        return detail.model_dump()
    except HTTPException:
        pass

    root = artifacts_root or analysis_service.ARTIFACTS
    if re.fullmatch(r"[0-9a-f]{32}", analysis_id):
        saved_path = root / analysis_id / "response.json"
        if saved_path.is_file():
            data = json.loads(saved_path.read_text(encoding="utf-8"))
            return {
                "analysis_id": data.get("analysis_id", analysis_id),
                "roll_id": data.get("roll_id") or f"ROLL-{analysis_id[:8].upper()}",
                "timestamp": datetime.now(UTC).isoformat(),
                "media_type": data.get("media_type", "image"),
                "preset": data.get("grading_preset", "standard"),
                "total_points": data.get("total_roll_penalty_points", 0),
                "points_per_100_sq_yds": data.get("points_per_100_sq_yds", 0.0),
                "grade": data.get("grade", "A"),
                "clean_yield_percent": data.get("clean_yield_percent", 100.0),
                "frames_processed": data.get("frames_processed", 1),
                "defect_count": data.get("defect_count", 0),
                "defect_breakdown_by_class": data.get("defect_breakdown_by_class", {}),
                "warnings": data.get("warnings", []),
                "machine_id": data.get("machine_id", "LOOM-01"),
                "shift": data.get("shift", "Shift A"),
                "inspected_by": data.get("inspected_by", "Shift Operator"),
                "fabric_width_inches": data.get("fabric_width_inches", 60.0),
                "inspected_length_inches": data.get("inspected_length_inches", 36.0),
                "pixels_per_inch": data.get("pixels_per_inch", 25.4),
                "track_alignment_warning": data.get("track_alignment_warning", False),
                "baseline_configured": False,
                "baseline_similarity_score": data.get("baseline_similarity_score"),
                "weave_deviation_flag": data.get("weave_deviation_flag", False),
            }

    raise HTTPException(
        status_code=404,
        detail=f"Inspection record '{analysis_id}' was not found for certificate export.",
    )


def generate_certificate_pdf(
    request: CertificateRequest,
    *,
    operator_fallback: str = "Shift Operator",
    artifacts_root: Path | None = None,
) -> tuple[bytes, str]:
    """Generate a downloadable ASTM D5430-13 Roll Quality Certificate PDF."""
    record = _load_certificate_source(
        request.analysis_id.strip(), artifacts_root=artifacts_root
    )

    roll_id = (
        request.roll_id.strip().upper()
        if request.roll_id and request.roll_id.strip()
        else str(record.get("roll_id") or f"ROLL-{request.analysis_id[:8].upper()}")
    )
    operator_name = (
        request.operator_name.strip()
        if request.operator_name and request.operator_name.strip()
        else str(record.get("inspected_by") or operator_fallback)
    )
    fabric_width = (
        float(request.fabric_width_inches)
        if request.fabric_width_inches is not None
        else float(record.get("fabric_width_inches", 60.0))
    )
    preset = request.grading_preset or str(record.get("preset", "standard"))
    preset_label = (
        "Export Strict (A <= 12, B <= 28)"
        if preset == "export_strict"
        else "Standard Buyer (A <= 20, B <= 40)"
    )

    grade = str(record.get("grade", "A"))
    total_points = int(record.get("total_points", 0))
    pts_density = float(record.get("points_per_100_sq_yds", 0.0))
    clean_yield = float(record.get("clean_yield_percent", 100.0))
    frames_processed = int(record.get("frames_processed", 1))
    defect_count = int(record.get("defect_count", 0))
    timestamp = str(record.get("timestamp") or datetime.now(UTC).isoformat())
    machine_id = str(record.get("machine_id", "LOOM-01"))
    shift = str(record.get("shift", "Shift A"))
    ppi = float(record.get("pixels_per_inch", 25.4))
    length_in = float(record.get("inspected_length_inches", 36.0))
    baseline_sim = record.get("baseline_similarity_score")
    weave_dev = bool(record.get("weave_deviation_flag", False))
    track_warn = bool(record.get("track_alignment_warning", False))

    raw_breakdown = record.get("defect_breakdown_by_class", {})
    breakdown: dict[str, ClassBreakdown] = {}
    if isinstance(raw_breakdown, dict):
        for cls_name, val in raw_breakdown.items():
            if isinstance(val, ClassBreakdown):
                breakdown[str(cls_name)] = val
            elif isinstance(val, dict):
                breakdown[str(cls_name)] = ClassBreakdown(
                    count=int(val.get("count", 0)),
                    points=int(val.get("points", 0)),
                )

    warnings = [str(w) for w in record.get("warnings", [])]
    if request.notes and request.notes.strip():
        warnings.append(f"Inspector Note: {request.notes.strip()}")

    cmds: list[str] = []

    def text(
        x: float, y: float, size: int, content: str, *, bold: bool = False
    ) -> None:
        font = "/F2" if bold else "/F1"
        cmds.append(
            f"BT {font} {size} Tf 1 0 0 1 {x:.1f} {y:.1f} Tm ({_pdf_escape(content)}) Tj ET"
        )

    def rect(
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        fill_rgb: tuple[float, float, float] | None = None,
        stroke_rgb: tuple[float, float, float] | None = None,
    ) -> None:
        if fill_rgb is not None:
            cmds.append(f"{fill_rgb[0]:.3f} {fill_rgb[1]:.3f} {fill_rgb[2]:.3f} rg")
        if stroke_rgb is not None:
            cmds.append(
                f"{stroke_rgb[0]:.3f} {stroke_rgb[1]:.3f} {stroke_rgb[2]:.3f} RG"
            )
        op = "B" if (fill_rgb and stroke_rgb) else ("f" if fill_rgb else "S")
        cmds.append(f"{x:.1f} {y:.1f} {w:.1f} {h:.1f} re {op}")
        cmds.append("0 0 0 rg 0 0 0 RG")

    # Header banner
    rect(42, 706, 528, 56, fill_rgb=(0.176, 0.165, 0.149))
    cmds.append("1 1 1 rg")
    cmds.append(
        f"BT /F2 16 Tf 1 0 0 1 56 738 Tm ({_pdf_escape('FABRIX-QA OFFICIAL ROLL QUALITY CERTIFICATE')}) Tj ET"
    )
    cmds.append("0.91 0.88 0.84 rg")
    cmds.append(
        f"BT /F1 9 Tf 1 0 0 1 56 720 Tm ({_pdf_escape('ASTM D5430-13 Four-Point Fabric Inspection System  |  Automated QA Report')}) Tj ET"
    )
    cmds.append("0 0 0 rg")

    # Grade Badge Box + Key KPIs
    grade_colors = {
        "A": ((0.902, 0.953, 0.929), (0.227, 0.490, 0.388)),
        "B": ((0.992, 0.949, 0.863), (0.651, 0.431, 0.078)),
        "C": ((0.988, 0.918, 0.902), (0.753, 0.290, 0.227)),
    }
    bg_rgb, fg_rgb = grade_colors.get(grade, grade_colors["A"])
    rect(42, 626, 136, 66, fill_rgb=bg_rgb, stroke_rgb=fg_rgb)
    cmds.append(f"{fg_rgb[0]:.3f} {fg_rgb[1]:.3f} {fg_rgb[2]:.3f} rg")
    cmds.append("BT /F2 9 Tf 1 0 0 1 54 674 Tm (FINAL GRADE) Tj ET")
    cmds.append(
        f"BT /F2 24 Tf 1 0 0 1 54 642 Tm ({_pdf_escape(f'Grade {grade}')}) Tj ET"
    )
    cmds.append("0 0 0 rg")

    rect(
        190, 626, 380, 66, fill_rgb=(0.980, 0.973, 0.961), stroke_rgb=(0.85, 0.82, 0.77)
    )
    text(204, 672, 9, "TOTAL PENALTY POINTS", bold=True)
    text(204, 650, 14, f"{total_points} pts", bold=True)
    text(320, 672, 9, "POINTS / 100 SQ. YDS", bold=True)
    text(320, 650, 14, f"{pts_density:.2f}", bold=True)
    text(452, 672, 9, "CLEAN YIELD", bold=True)
    text(452, 650, 14, f"{clean_yield:.1f}%", bold=True)
    text(
        204,
        634,
        8,
        f"Active Defects: {defect_count}   |   Frames Processed: {frames_processed}",
    )

    # Metadata block
    y = 602.0
    text(42, y, 11, "1. Inspection Metadata & Calibration", bold=True)
    y -= 10
    rect(42, y - 92, 528, 92, stroke_rgb=(0.85, 0.82, 0.77))
    meta_rows = [
        (
            "Roll ID:",
            roll_id,
            "Inspection Date:",
            timestamp[:19].replace("T", " ") + " UTC",
        ),
        (
            "Analysis ID:",
            str(record.get("analysis_id", request.analysis_id)),
            "Machine / Shift:",
            f"{machine_id} / {shift}",
        ),
        (
            "Operator:",
            operator_name,
            "Grading Standard:",
            f"ASTM D5430-13 ({preset_label})",
        ),
        (
            "Fabric Width:",
            f"{fabric_width:.1f} in  (Length {length_in:.1f} in)",
            "Calibration:",
            f"{ppi:.1f} px/in  |  Media: {record.get('media_type', 'image')}",
        ),
    ]
    my = y - 18
    for l1, v1, l2, v2 in meta_rows:
        text(52, my, 9, l1, bold=True)
        text(122, my, 9, v1[:34])
        text(306, my, 9, l2, bold=True)
        text(392, my, 9, v2[:32])
        my -= 21

    # Defect breakdown table
    y = y - 114
    text(42, y, 11, "2. Defect Breakdown by Class", bold=True)
    y -= 8
    rect(
        42,
        y - 20,
        528,
        20,
        fill_rgb=(0.945, 0.925, 0.895),
        stroke_rgb=(0.85, 0.82, 0.77),
    )
    text(54, y - 14, 9, "DEFECT CLASS", bold=True)
    text(300, y - 14, 9, "OBSERVATIONS", bold=True)
    text(430, y - 14, 9, "PENALTY POINTS", bold=True)
    y -= 20

    if not breakdown:
        rect(42, y - 22, 528, 22, stroke_rgb=(0.85, 0.82, 0.77))
        text(54, y - 15, 9, "No active defects recorded (0 penalty points).")
        y -= 22
    else:
        for cls_name, entry in sorted(
            breakdown.items(), key=lambda kv: (-kv[1].points, kv[0])
        ):
            if y < 180:
                break
            rect(42, y - 20, 528, 20, stroke_rgb=(0.88, 0.85, 0.80))
            label = cls_name.replace("_", " ").title()
            text(54, y - 14, 9, label)
            text(300, y - 14, 9, str(entry.count))
            text(430, y - 14, 9, f"{entry.points} pts")
            y -= 20

    # Baseline & Warnings
    y -= 22
    text(42, y, 11, "3. Golden Baseline, Track Alignment & QA Warnings", bold=True)
    y -= 14
    baseline_line = (
        f"Golden Sample Similarity: {baseline_sim:.1f}% ({'WEAVE DEVIATION FLAGGED' if weave_dev else 'Within Baseline Tolerance'})"
        if baseline_sim is not None
        else "Golden Sample Baseline: Not configured for this inspection"
    )
    text(48, y, 9, baseline_line, bold=weave_dev)
    y -= 14
    text(
        48,
        y,
        9,
        f"Track Alignment Check: {'WARNING - Repeated X-track defect alignment detected' if track_warn else 'Normal - No repeated track drift flagged'}",
        bold=track_warn,
    )
    y -= 16

    for warning in warnings[:5]:
        for wrapped in _wrap_text(f"- {warning}", max_chars=92):
            if y < 68:
                break
            text(48, y, 8, wrapped)
            y -= 12

    # Footer
    cmds.append("0.85 0.82 0.77 RG 42 48 m 570 48 l S 0 0 0 RG")
    text(
        42,
        34,
        8,
        f"Generated by FabriX-QA  |  Certificate Ref: {roll_id}  |  Issued: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S')} UTC",
    )

    pdf_bytes = _build_pdf_document(cmds)
    safe_roll = re.sub(r"[^A-Za-z0-9_-]", "-", roll_id)
    return pdf_bytes, f"FabriX-QA-Certificate-{safe_roll}.pdf"

"""Downloadable PDF Roll Quality Certificate endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.core.security import AuthenticatedPrincipal, require_inspector
from app.schemas.grading import CertificateRequest
from app.services import report_service

router = APIRouter(tags=["reports"])


@router.post("/report/certificate")
def export_roll_certificate(
    payload: CertificateRequest,
    principal: Annotated[AuthenticatedPrincipal, Depends(require_inspector)],
) -> Response:
    """Generate and return a downloadable ASTM D5430-13 Roll Quality Certificate PDF."""
    pdf_bytes, filename = report_service.generate_certificate_pdf(
        payload, operator_fallback=principal.full_name
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )

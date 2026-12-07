"""Roll Quality Certificate compilation endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.security import UserRole, get_current_role
from app.schemas.grading import CertificateRequest, RollQualityCertificate
from app.services import report_service

router = APIRouter(tags=["reports"])


@router.post("/report/certificate", response_model=RollQualityCertificate)
def create_roll_certificate(
    payload: CertificateRequest,
    role: Annotated[UserRole, Depends(get_current_role)],
) -> RollQualityCertificate:
    """Compile a structured ASTM D5430-13 Roll Quality Certificate payload."""
    return report_service.compile_roll_certificate(payload, role=role)

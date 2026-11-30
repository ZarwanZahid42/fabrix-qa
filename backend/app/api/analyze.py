"""Local, unauthenticated demo upload and narrowly scoped annotated-media routes."""

import re

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.schemas.analysis import AnalysisResponse
from app.services import analysis_service

router = APIRouter(prefix="/api", tags=["local-demo"])


@router.post("/analyze", response_model=AnalysisResponse)
def analyze(file: UploadFile) -> AnalysisResponse:
    """Blocking request/response executed in FastAPI's worker thread pool."""
    return analysis_service.analyze_upload(file)


@router.get("/results/{analysis_id}/{filename}")
def annotated_result(analysis_id: str, filename: str) -> FileResponse:
    """Serve only published images/videos, never uploads, logs or arbitrary paths."""
    if not re.fullmatch(r"[0-9a-f]{32}", analysis_id) or filename not in {
        "annotated.png",
        "annotated.webm",
    }:
        raise HTTPException(404, "Result not found")
    directory = analysis_service.ARTIFACTS / analysis_id
    path = directory / filename
    if not (directory / "response.json").is_file() or not path.is_file():
        raise HTTPException(404, "Result not found")
    return FileResponse(
        path,
        media_type="image/png" if filename.endswith(".png") else "video/webm",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )

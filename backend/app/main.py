"""FastAPI application wiring ASTM D5430-13 single & roll-batch grading, baseline, RBAC, and certificates."""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.alerts import router as alerts_router
from app.api.analyze import roll_router
from app.api.analyze import router as analyze_router
from app.api.grading import router as grading_router
from app.api.reports import router as reports_router

app = FastAPI(title="FabriX-QA API", version="0.3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get(
        "FABRIX_FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(","),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["Content-Type", "X-User-Role"],
)

# Primary /api-prefixed routes preserving existing frontend compatibility
app.include_router(analyze_router)
app.include_router(roll_router, prefix="/api")
app.include_router(grading_router, prefix="/api")
app.include_router(alerts_router, prefix="/api")
app.include_router(reports_router, prefix="/api")

# Direct root-level routes (/analyze-roll, /recalculate-grade, /baseline/golden, /report/certificate, /alerts/acknowledge)
app.include_router(roll_router, include_in_schema=True)
app.include_router(grading_router, include_in_schema=True)
app.include_router(alerts_router, include_in_schema=True)
app.include_router(reports_router, include_in_schema=True)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Return the scaffold service health status."""
    return {"status": "ok", "service": "fabrix-qa-backend"}

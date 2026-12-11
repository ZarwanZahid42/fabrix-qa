"""FastAPI application wiring SQLite DB, JWT auth, 3-role RBAC, ASTM D5430-13 grading, and maintenance APIs."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.alerts import router as alerts_router
from app.api.analyze import roll_router
from app.api.analyze import router as analyze_router
from app.api.auth import router as auth_router
from app.api.grading import router as grading_router
from app.api.history import router as history_router
from app.api.machines import router as machines_router
from app.api.reports import router as reports_router
from app.db.database import init_db_and_seed
from app.services import analysis_service


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize SQLite DB, prune expired demo artifacts on startup, and stop the warm AI worker on exit."""
    init_db_and_seed()
    analysis_service.cleanup_old_artifacts()
    try:
        yield
    finally:
        analysis_service.shutdown_worker()


app = FastAPI(title="FabriX-QA API", version="0.5.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get(
        "FABRIX_FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(","),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-User-Role"],
)

# Primary /api-prefixed routes preserving existing frontend compatibility
app.include_router(analyze_router)
app.include_router(roll_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(grading_router, prefix="/api")
app.include_router(alerts_router, prefix="/api")
app.include_router(machines_router, prefix="/api")
app.include_router(history_router, prefix="/api")
app.include_router(reports_router, prefix="/api")

# Direct root-level routes
app.include_router(auth_router, include_in_schema=True)
app.include_router(roll_router, include_in_schema=True)
app.include_router(grading_router, include_in_schema=True)
app.include_router(alerts_router, include_in_schema=True)
app.include_router(machines_router, include_in_schema=True)
app.include_router(history_router, include_in_schema=True)
app.include_router(reports_router, include_in_schema=True)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Return the scaffold service health status."""
    return {"status": "ok", "service": "fabrix-qa-backend"}

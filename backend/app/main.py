"""FastAPI health and unauthenticated local detection/grading demo; no production auth."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.analyze import router
from app.services import analysis_service


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Prune expired demo artifacts on startup and stop the warm AI worker on exit."""
    analysis_service.cleanup_old_artifacts()
    try:
        yield
    finally:
        analysis_service.shutdown_worker()


app = FastAPI(title="FabriX-QA API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get(
        "FABRIX_FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(","),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.include_router(router)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Return the scaffold service health status."""
    return {"status": "ok", "service": "fabrix-qa-backend"}

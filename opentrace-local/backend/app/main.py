"""
OpenTrace Local — Main Application Entrypoint.

Privacy-preserving, local-first OSINT investigation assistant.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    challenges_router,
    chat_router,
    evidence_router,
    indicators_router,
    investigations_router,
    providers_router,
    reports_router,
    scans_router,
)
from app.config import settings
from app.db import close_db, init_indexes
from app.logging_config import setup_logging


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application startup and shutdown lifecycle."""
    setup_logging()
    await init_indexes()
    yield
    await close_db()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Local-first, privacy-preserving OSINT investigation assistant.",
    lifespan=lifespan,
)

# CORS Configuration — Restricted to local frontend origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_ORIGIN, "http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next: Any) -> Response:
    """Applies defensive HTTP security headers to all responses."""
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


# Mount API Routers
app.include_router(investigations_router)
app.include_router(indicators_router)
app.include_router(chat_router)
app.include_router(scans_router)
app.include_router(providers_router)
app.include_router(reports_router)
app.include_router(evidence_router)
app.include_router(challenges_router)


@app.get("/")
async def root_status() -> dict[str, Any]:
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "status": "online",
        "privacy": "local-first / zero-telemetry",
        "docs_url": "/docs",
    }


@app.get("/api/health")
async def health_check() -> dict[str, Any]:
    return {
        "status": "healthy",
        "host": settings.HOST,
        "port": settings.PORT,
        "retention_hours": settings.RAW_RETENTION_HOURS,
    }

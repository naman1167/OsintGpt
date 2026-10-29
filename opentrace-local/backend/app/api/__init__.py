"""OpenTrace Local API Routers Package."""

from app.api.challenges import router as challenges_router
from app.api.chat import router as chat_router
from app.api.evidence import router as evidence_router
from app.api.indicators import router as indicators_router
from app.api.investigations import router as investigations_router
from app.api.providers import router as providers_router
from app.api.reports import router as reports_router
from app.api.scans import router as scans_router

__all__ = [
    "challenges_router",
    "chat_router",
    "evidence_router",
    "indicators_router",
    "investigations_router",
    "providers_router",
    "reports_router",
    "scans_router",
]

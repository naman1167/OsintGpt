"""
OpenTrace Local — Providers & Tools Management API Router.

Provides dynamic status inspection for all local binaries and external API providers.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.local_tools.registry import get_local_tools_metadata
from app.providers.registry import get_provider, get_providers_metadata
from app.schemas.provider import ProviderMetadataResponse

router = APIRouter(prefix="/api/providers", tags=["providers"])


@router.get("", response_model=list[ProviderMetadataResponse])
async def list_all_providers_and_tools() -> list[ProviderMetadataResponse]:
    """Returns dynamic status metadata for all registered local tools and API providers."""
    local_meta = get_local_tools_metadata()
    api_meta = get_providers_metadata()
    return local_meta + api_meta


@router.get("/{provider_id}/health")
async def check_provider_health(provider_id: str) -> dict[str, Any]:
    """Executes a non-intrusive health verification on a specific provider."""
    prov = get_provider(provider_id)
    if not prov:
        raise HTTPException(status_code=404, detail="Provider not found")

    is_healthy = await prov.health_check()
    return {
        "id": provider_id,
        "name": prov.metadata.name,
        "is_healthy": is_healthy,
        "status": prov.get_status(),
        "is_configured": prov.is_configured(),
    }

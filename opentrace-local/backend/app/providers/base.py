"""
OpenTrace Local — Base API Provider Interface.

Abstract class for all external OSINT API adapters with rate-limiting,
caching, structured findings, and dynamic status computation.
"""

from __future__ import annotations

import abc

from pydantic import BaseModel

from app.schemas.finding import NormalizedFinding
from app.schemas.provider import ProviderStatus


class ProviderMetadata(BaseModel):
    id: str
    name: str
    category: str
    supported_indicators: list[str]
    is_network_enabled: bool = True
    requires_key: bool = False
    docs_url: str = ""
    terms_url: str = ""
    free_tier_status: str = (
        "Current pricing/limits not verified; check official provider documentation."
    )
    privacy_notes: str = ""
    limitations: str = ""
    enabled_by_default: bool = False


class BaseProvider(abc.ABC):
    """Abstract base class for external API OSINT providers."""

    metadata: ProviderMetadata

    @abc.abstractmethod
    def is_configured(self) -> bool:
        """Checks if required API keys or environment variables are present."""
        ...

    @abc.abstractmethod
    async def health_check(self) -> bool:
        """Verifies reachability and API key validity."""
        ...

    def get_status(self) -> ProviderStatus:
        """Dynamically computes the runtime status of the provider."""
        if not self.metadata.requires_key:
            return "available"
        if self.is_configured():
            return "configured"
        return "not_configured"

    @abc.abstractmethod
    async def query(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        """Executes the external API query and returns normalized findings."""
        ...

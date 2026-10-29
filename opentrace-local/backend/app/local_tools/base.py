"""
OpenTrace Local — Base Local Tool Wrapper.

Abstract interface for local subprocess-based OSINT tool execution.
"""

from __future__ import annotations

import abc

from pydantic import BaseModel

from app.schemas.finding import NormalizedFinding
from app.schemas.provider import ProviderStatus


class LocalToolMetadata(BaseModel):
    id: str
    name: str
    category: str
    executable_name: str
    supported_indicators: list[str]
    is_network_enabled: bool = False
    docs_url: str = ""
    terms_url: str = ""
    free_tier_status: str = "Open Source / Local Binary"
    privacy_notes: str = ""
    limitations: str = ""
    enabled_by_default: bool = True


class BaseLocalTool(abc.ABC):
    """Abstract base class for safe local tool subprocess adapters."""

    metadata: LocalToolMetadata

    @abc.abstractmethod
    def is_installed(self) -> bool:
        """Checks if the local tool binary is available in the system PATH."""
        ...

    @abc.abstractmethod
    def get_version(self) -> str:
        """Queries the version of the installed tool binary."""
        ...

    def get_status(self) -> ProviderStatus:
        """Computes dynamic runtime status of the tool."""
        if self.is_installed():
            return "available"
        return "not_configured"

    @abc.abstractmethod
    async def run(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        """Executes the tool safely and returns normalized findings."""
        ...

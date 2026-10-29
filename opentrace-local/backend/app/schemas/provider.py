"""
OpenTrace Local — Provider & Tool Metadata Schemas.

Dynamic status tracking reflecting real-time configuration and verified capabilities.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ProviderStatus = Literal[
    "implemented",
    "configured",
    "available",
    "not_configured",
    "invalid_credentials",
    "rate_limited",
    "temporarily_unavailable",
    "disabled",
    "terms_restricted",
    "unknown",
]


class ProviderMetadataResponse(BaseModel):
    id: str
    name: str
    category: str
    type: Literal["local_binary", "public_api", "optional_api", "disabled_active_probe"]
    supported_indicators: list[str]
    status: ProviderStatus
    is_network_enabled: bool
    requires_key: bool
    is_key_configured: bool
    free_tier_status: str = Field(
        default="Current pricing/limits not verified; check official provider documentation."
    )
    docs_url: str = ""
    terms_url: str = ""
    privacy_notes: str = ""
    limitations: str = ""
    enabled_by_default: bool = False

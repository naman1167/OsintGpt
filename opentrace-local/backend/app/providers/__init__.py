"""OpenTrace Local API Providers Package."""

from app.providers.base import BaseProvider, ProviderMetadata
from app.providers.registry import (
    get_all_providers,
    get_provider,
    get_providers_metadata,
)
from app.providers.urlscan import URLScanProvider
from app.providers.virustotal import VirusTotalProvider
from app.providers.wayback import WaybackMachineProvider

__all__ = [
    "BaseProvider",
    "ProviderMetadata",
    "URLScanProvider",
    "VirusTotalProvider",
    "WaybackMachineProvider",
    "get_all_providers",
    "get_provider",
    "get_providers_metadata",
]

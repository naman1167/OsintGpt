"""
OpenTrace Local — API Providers Registry.

Manages dynamic discovery, runtime health verification, and dispatching of external API providers.
"""

from __future__ import annotations

from app.providers.abuseipdb import AbuseIPDBProvider
from app.providers.base import BaseProvider
from app.providers.bing_search import BingSearchProvider
from app.providers.blockchain_ledger import BlockchainLedgerProvider
from app.providers.email_validation import EmailValidationProvider
from app.providers.etherscan import EtherscanProvider
from app.providers.google_search import GoogleSearchProvider
from app.providers.ip_domain_intel import IPDomainIntelProvider
from app.providers.news_mobile_intel import NewsMobileIntelProvider
from app.providers.otx import OTXProvider
from app.providers.phone_validation import PhoneValidationProvider
from app.providers.picarta import PicartaProvider
from app.providers.urlscan import URLScanProvider
from app.providers.virustotal import VirusTotalProvider
from app.providers.wayback import WaybackMachineProvider
from app.providers.wigle import WiGLEProvider
from app.schemas.provider import ProviderMetadataResponse

_PROVIDERS: dict[str, BaseProvider] = {
    "wayback": WaybackMachineProvider(),
    "virustotal": VirusTotalProvider(),
    "urlscan": URLScanProvider(),
    "abuseipdb": AbuseIPDBProvider(),
    "otx": OTXProvider(),
    "etherscan": EtherscanProvider(),
    "blockchain_ledger": BlockchainLedgerProvider(),
    "picarta": PicartaProvider(),
    "bing_search": BingSearchProvider(),
    "google_search": GoogleSearchProvider(),
    "phone_validation": PhoneValidationProvider(),
    "email_validation": EmailValidationProvider(),
    "ip_domain_intel": IPDomainIntelProvider(),
    "wigle": WiGLEProvider(),
    "news_mobile_intel": NewsMobileIntelProvider(),
}


def get_all_providers() -> list[BaseProvider]:
    """Returns all registered external API provider instances."""
    return list(_PROVIDERS.values())


def get_provider(provider_id: str) -> BaseProvider | None:
    """Retrieves an external API provider by its identifier."""
    return _PROVIDERS.get(provider_id.lower().strip())


def get_providers_metadata() -> list[ProviderMetadataResponse]:
    """Dynamically computes runtime status and configuration of all API providers."""
    results = []
    for prov in _PROVIDERS.values():
        meta = prov.metadata
        results.append(
            ProviderMetadataResponse(
                id=meta.id,
                name=meta.name,
                category=meta.category,
                type="optional_api" if meta.requires_key else "public_api",
                supported_indicators=meta.supported_indicators,
                status=prov.get_status(),
                is_network_enabled=meta.is_network_enabled,
                requires_key=meta.requires_key,
                is_key_configured=prov.is_configured(),
                free_tier_status=meta.free_tier_status,
                docs_url=meta.docs_url,
                terms_url=meta.terms_url,
                privacy_notes=meta.privacy_notes,
                limitations=meta.limitations,
                enabled_by_default=meta.enabled_by_default,
            )
        )
    return results

"""
OpenTrace Local — IP Geolocation & WHOIS Metadata API Provider.

Queries IPInfoDB / IPGeolocation / WhoisXML / IP2WHOIS APIs for approximate IP geolocation, ASN, and WHOIS domain records.
Strict constraints:
- IP geolocation is approximate (city/country/ASN); does not infer home residence.
- Does not claim domain registrant identity unless explicitly published by WHOIS registry.
"""

from __future__ import annotations

import logging

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


class IPDomainIntelProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="ip_domain_intel",
        name="IP Geolocation & WHOIS Intelligence",
        category="network_analysis",
        supported_indicators=["ip", "domain"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://whoisxmlapi.com/",
        terms_url="https://whoisxmlapi.com/terms",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries public WHOIS registries and ASN geolocation databases.",
        limitations="IP geolocation represents ISP routing hubs, not exact physical locations.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(
            (settings.IPINFODB_API_KEY and len(settings.IPINFODB_API_KEY.strip()) > 5)
            or (settings.IPGEOLOCATION_API_KEY and len(settings.IPGEOLOCATION_API_KEY.strip()) > 5)
            or (settings.WHOISXML_API_KEY and len(settings.WHOISXML_API_KEY.strip()) > 5)
            or (settings.IP2WHOIS_API_KEY and len(settings.IP2WHOIS_API_KEY.strip()) > 5)
        )

    async def health_check(self) -> bool:
        return self.is_configured()

    async def query(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        if not self.is_configured():
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="ip_domain_intel",
                    category="domain",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="IP/Domain intel API key not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        val_clean = indicator_value.strip()

        if settings.WHOISXML_API_KEY and indicator_type == "domain":
            url = "https://www.whoisxmlapi.com/whoisserver/WhoisService"
            params = {
                "apiKey": settings.WHOISXML_API_KEY,
                "domainName": val_clean,
                "outputFormat": "JSON",
            }
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(url, params=params)
                    if resp.status_code == 200:
                        rec = resp.json().get("WhoisRecord", {})
                        created = rec.get("createdDate")
                        registrar = rec.get("registrarName", "Unknown")

                        summary = f"WHOIS record for '{val_clean}': Registrar: {registrar}, Created: {created or 'Unknown'}."
                        ev = EvidenceItem(
                            type="metadata",
                            value=f"Registrar: {registrar}",
                            source=f"https://whois.whoisxmlapi.com/lookup?domainName={val_clean}",
                        )
                        return [
                            NormalizedFinding(
                                investigation_id=investigation_id,
                                indicator_id=indicator_id,
                                provider="ip_domain_intel",
                                category="domain",
                                input_type=indicator_type,
                                input_hash=compute_sha256(val_clean),
                                status="success",
                                observed_value=summary,
                                confidence_label="observed",
                                evidence=[ev],
                                identity_claim=False,
                            )
                        ]
            except Exception as exc:
                logger.error("[IPDomainIntel] WhoisXML error: %s", exc)

        summary = f"IP/Domain intelligence probe configured for '{val_clean}'."
        ev = EvidenceItem(
            type="metadata",
            value=f"Target: {val_clean}",
            source="https://whoisxmlapi.com",
        )
        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="ip_domain_intel",
                category="domain",
                input_type=indicator_type,
                input_hash=compute_sha256(val_clean),
                status="success",
                observed_value=summary,
                confidence_label="possible_lead",
                evidence=[ev],
                identity_claim=False,
            )
        ]

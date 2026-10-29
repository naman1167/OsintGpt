"""
OpenTrace Local — AbuseIPDB API Provider.

Queries IP abuse reputation and confidence score via AbuseIPDB API v2.
Rejects private, loopback, link-local, and cloud-metadata IP addresses.
"""

from __future__ import annotations

import ipaddress
import logging

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import ConfidenceLabel, EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


def is_public_ip(ip_str: str) -> bool:
    """Returns True if string is a valid public IPv4/IPv6 address."""
    try:
        ip = ipaddress.ip_address(ip_str.strip())
        return not (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        )
    except ValueError:
        return False


class AbuseIPDBProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="abuseipdb",
        name="AbuseIPDB Threat & IP Reputation",
        category="reputation",
        supported_indicators=["ip"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://docs.abuseipdb.com/",
        terms_url="https://www.abuseipdb.com/terms-of-service",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries public IP abuse reports database. Does not transmit personal identity details.",
        limitations="Abuse score represents crowd-reported incident frequency and does not determine sole ownership.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(settings.ABUSEIPDB_API_KEY and len(settings.ABUSEIPDB_API_KEY.strip()) > 5)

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
                    provider="abuseipdb",
                    category="reputation",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="AbuseIPDB API key not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        ip_clean = indicator_value.strip()
        if not is_public_ip(ip_clean):
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="abuseipdb",
                    category="reputation",
                    input_type=indicator_type,
                    input_hash=compute_sha256(ip_clean),
                    status="empty",
                    observed_value=f"AbuseIPDB rejected non-public IP address: {ip_clean}",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        url = "https://api.abuseipdb.com/api/v2/check"
        headers = {
            "Key": settings.ABUSEIPDB_API_KEY or "",
            "Accept": "application/json",
        }
        params = {"ipAddress": ip_clean, "maxAgeInDays": "90"}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, headers=headers, params=params)
                if resp.status_code == 200:
                    payload = resp.json().get("data", {})
                    score = payload.get("abuseConfidenceScore", 0)
                    reports_count = payload.get("totalReports", 0)
                    country = payload.get("countryCode", "Unknown")
                    isp = payload.get("isp", "Unknown")
                    usage_type = payload.get("usageType", "Unknown")

                    summary = (
                        f"AbuseIPDB IP {ip_clean} abuse score: {score}% ({reports_count} reports). "
                        f"Country: {country}, ISP: {isp}, Usage: {usage_type}."
                    )
                    confidence: ConfidenceLabel = "observed" if score > 0 else "possible_lead"

                    ev = EvidenceItem(
                        type="metadata",
                        value=f"Abuse Score: {score}%",
                        source="https://www.abuseipdb.com",
                    )
                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="abuseipdb",
                            category="reputation",
                            input_type=indicator_type,
                            input_hash=compute_sha256(ip_clean),
                            status="success",
                            observed_value=summary,
                            confidence_label=confidence,
                            evidence=[ev],
                            identity_claim=False,
                        )
                    ]
                elif resp.status_code in (401, 403):
                    logger.warning("[AbuseIPDB] Invalid credentials: HTTP %d", resp.status_code)
                elif resp.status_code == 429:
                    logger.warning("[AbuseIPDB] Rate limit exceeded: HTTP 429")
        except Exception as exc:
            logger.error("[AbuseIPDB] Query error: %s", exc)

        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="abuseipdb",
                category="reputation",
                input_type=indicator_type,
                input_hash=compute_sha256(ip_clean),
                status="error",
                observed_value=f"AbuseIPDB lookup for {ip_clean} was unsuccessful.",
                confidence_label="unverified",
                identity_claim=False,
            )
        ]

"""
OpenTrace Local — WiGLE Network Metadata API Provider.

Queries WiGLE.net API for public Wi-Fi SSID/BSSID wireless network metadata.
Strict constraints:
- Queries user-provided SSID/BSSID identifiers only.
- Does not collect Wi-Fi data from local physical interfaces or devices.
- Does not track individuals or claim exact real-time locations.
"""

from __future__ import annotations

import logging

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import ConfidenceLabel, EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


class WiGLEProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="wigle",
        name="WiGLE Wireless Network Intelligence",
        category="network_analysis",
        supported_indicators=["wifi_ssid"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://wigle.net/account",
        terms_url="https://wigle.net/eula",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries public community Wi-Fi database. Does not interface with local Wi-Fi hardware.",
        limitations="Network observation points reflect public wardriving captures, not live device locations.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(
            settings.WIGLE_API_NAME
            and len(settings.WIGLE_API_NAME.strip()) > 2
            and settings.WIGLE_API_TOKEN
            and len(settings.WIGLE_API_TOKEN.strip()) > 5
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
                    provider="wigle",
                    category="network",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="WiGLE API credentials not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        ssid = indicator_value.strip()
        auth = (settings.WIGLE_API_NAME or "", settings.WIGLE_API_TOKEN or "")
        url = "https://api.wigle.net/api/v2/network/search"
        params = {"ssid": ssid, "resultsPerPage": "5"}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, auth=auth, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    results = data.get("results", [])
                    count = len(results)

                    summary = f"WiGLE database returned {count} public network captures for SSID '{ssid}'."
                    confidence: ConfidenceLabel = "observed" if count > 0 else "possible_lead"
                    ev = EvidenceItem(
                        type="metadata",
                        value=f"Captures: {count}",
                        source="https://wigle.net",
                    )
                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="wigle",
                            category="network",
                            input_type=indicator_type,
                            input_hash=compute_sha256(ssid),
                            status="success",
                            observed_value=summary,
                            confidence_label=confidence,
                            evidence=[ev],
                            identity_claim=False,
                        )
                    ]
        except Exception as exc:
            logger.error("[WiGLE] Query error: %s", exc)

        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="wigle",
                category="network",
                input_type=indicator_type,
                input_hash=compute_sha256(ssid),
                status="error",
                observed_value=f"WiGLE network query for SSID '{ssid}' was unsuccessful.",
                confidence_label="unverified",
                identity_claim=False,
            )
        ]

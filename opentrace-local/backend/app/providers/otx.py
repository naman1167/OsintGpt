"""
OpenTrace Local — AlienVault OTX Threat Intelligence API Provider.

Queries community pulses and threat indicators for domains, URLs, IPs, and file hashes.
"""

from __future__ import annotations

import logging

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import ConfidenceLabel, EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


class OTXProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="otx",
        name="AlienVault OTX Threat Intelligence",
        category="reputation",
        supported_indicators=["domain", "url", "ip", "file_hash"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://otx.alienvault.com/api",
        terms_url="https://otx.alienvault.com/terms",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries community pulse indicators. Does not submit private data.",
        limitations="Pulses are submitted by security community members and require corroboration.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(settings.OTX_API_KEY and len(settings.OTX_API_KEY.strip()) > 5)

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
                    provider="otx",
                    category="reputation",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="AlienVault OTX API key not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        val_clean = indicator_value.strip()
        headers = {"X-OTX-API-KEY": settings.OTX_API_KEY or ""}

        # Determine endpoint by type
        if indicator_type == "domain":
            endpoint = f"https://otx.alienvault.com/api/v1/indicators/domain/{val_clean}/general"
        elif indicator_type == "ip":
            endpoint = f"https://otx.alienvault.com/api/v1/indicators/IPv4/{val_clean}/general"
        elif indicator_type == "file_hash":
            endpoint = f"https://otx.alienvault.com/api/v1/indicators/file/{val_clean}/general"
        else:
            endpoint = f"https://otx.alienvault.com/api/v1/indicators/url/{val_clean}/general"

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(endpoint, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    pulse_info = data.get("pulse_info", {})
                    count = pulse_info.get("count", 0)
                    pulses = pulse_info.get("pulses", [])
                    pulse_names = [p.get("name") for p in pulses[:3] if p.get("name")]

                    summary = f"AlienVault OTX found {count} pulses referencing '{val_clean}'."
                    if pulse_names:
                        summary += f" Recent pulses: {', '.join(pulse_names)}."

                    confidence: ConfidenceLabel = "observed" if count > 0 else "possible_lead"
                    ev = EvidenceItem(
                        type="metadata",
                        value=f"Pulses: {count}",
                        source="https://otx.alienvault.com",
                    )
                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="otx",
                            category="reputation",
                            input_type=indicator_type,
                            input_hash=compute_sha256(val_clean),
                            status="success",
                            observed_value=summary,
                            confidence_label=confidence,
                            evidence=[ev],
                            identity_claim=False,
                        )
                    ]
        except Exception as exc:
            logger.error("[AlienVault OTX] Query error: %s", exc)

        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="otx",
                category="reputation",
                input_type=indicator_type,
                input_hash=compute_sha256(val_clean),
                status="error",
                observed_value=f"AlienVault OTX query for '{val_clean}' was unsuccessful.",
                confidence_label="unverified",
                identity_claim=False,
            )
        ]

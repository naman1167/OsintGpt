"""
OpenTrace Local — Technical Phone Validation API Provider (Numverify & Veriphone).

Queries Numverify / Veriphone APIs for technical phone formatting, validity, country code, and carrier/line type.
Strict constraints:
- Does not retrieve caller identity, private names, or photos.
- Does not probe payment apps or infer ownership.
- Preserves phone as user-provided evidence; masks phone numbers in UI summaries.
- identity_claim=False invariant strictly enforced.
"""

from __future__ import annotations

import logging

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import ConfidenceLabel, EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


def mask_phone_number(phone: str) -> str:
    """Masks middle digits of phone number for safe display."""
    p = phone.strip()
    if len(p) <= 6:
        return p[:2] + "***"
    return p[:5] + "***" + p[-4:]


class PhoneValidationProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="phone_validation",
        name="Technical Phone Format & Carrier Validation",
        category="phone_analysis",
        supported_indicators=["phone"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://numverify.com/documentation",
        terms_url="https://numverify.com/terms",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries technical ITU/carrier format specifications. Does not retrieve subscriber names or personal identity.",
        limitations="Carrier and line type are technical network attributes, not subscriber identities.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(
            (settings.NUMVERIFY_API_KEY and len(settings.NUMVERIFY_API_KEY.strip()) > 5)
            or (settings.VERIPHONE_API_KEY and len(settings.VERIPHONE_API_KEY.strip()) > 5)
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
                    provider="phone_validation",
                    category="phone",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="Phone validation API key not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        raw_phone = indicator_value.strip()
        masked = mask_phone_number(raw_phone)

        if settings.NUMVERIFY_API_KEY:
            url = "http://apilayer.net/api/validate"
            params = {"access_key": settings.NUMVERIFY_API_KEY, "number": raw_phone}
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(url, params=params)
                    if resp.status_code == 200:
                        data = resp.json()
                        valid = data.get("valid", False)
                        country_name = data.get("country_name", "Unknown")
                        location = data.get("location", "Unknown")
                        carrier = data.get("carrier", "Unknown")
                        line_type = data.get("line_type", "Unknown")

                        summary = (
                            f"Phone {masked} valid: {valid}. Country: {country_name} ({location}), "
                            f"Carrier: {carrier}, Line Type: {line_type}."
                        )
                        confidence: ConfidenceLabel = "observed" if valid else "unverified"
                        ev = EvidenceItem(
                            type="metadata",
                            value=f"Carrier: {carrier}",
                            source="https://numverify.com",
                        )
                        return [
                            NormalizedFinding(
                                investigation_id=investigation_id,
                                indicator_id=indicator_id,
                                provider="phone_validation",
                                category="phone",
                                input_type=indicator_type,
                                input_hash=compute_sha256(raw_phone),
                                status="success",
                                observed_value=summary,
                                confidence_label=confidence,
                                evidence=[ev],
                                identity_claim=False,
                            )
                        ]
            except Exception as exc:
                logger.error("[PhoneValidation] Numverify error: %s", exc)

        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="phone_validation",
                category="phone",
                input_type=indicator_type,
                input_hash=compute_sha256(raw_phone),
                status="error",
                observed_value=f"Technical phone validation query for '{masked}' was unsuccessful.",
                confidence_label="unverified",
                identity_claim=False,
            )
        ]

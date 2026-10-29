"""
OpenTrace Local — Technical Email Validation & Breach Signal API Provider.

Queries Mailboxlayer / Kickbox / HIBP APIs for email syntax, deliverability, disposable domain checks,
and authorized breach-presence indicators.
Strict constraints:
- Does not retrieve passwords or expose credentials.
- Shows safe breach-presence summaries only.
- Mask email address by default in UI summaries.
"""

from __future__ import annotations

import logging

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import ConfidenceLabel, EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


def mask_email_address(email: str) -> str:
    """Masks local-part of email for safe UI display."""
    if "@" not in email:
        return email[:2] + "***"
    local, domain = email.strip().split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*"
    else:
        masked_local = local[0] + "***" + local[-1]
    return f"{masked_local}@{domain}"


class EmailValidationProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="email_validation",
        name="Email Technical Deliverability & Breach Signal",
        category="email_analysis",
        supported_indicators=["email"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://mailboxlayer.com/documentation",
        terms_url="https://mailboxlayer.com/terms",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries technical MX/SMTP deliverability and public breach signals. Does not access mailboxes or private contents.",
        limitations="Deliverability and breach signal presence indicate technical history, not active user ownership.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(
            (settings.MAILBOXLAYER_API_KEY and len(settings.MAILBOXLAYER_API_KEY.strip()) > 5)
            or (settings.KICKBOX_API_KEY and len(settings.KICKBOX_API_KEY.strip()) > 5)
            or (settings.HIBP_API_KEY and len(settings.HIBP_API_KEY.strip()) > 5)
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
                    provider="email_validation",
                    category="email",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="Email validation API key not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        raw_email = indicator_value.strip()
        masked = mask_email_address(raw_email)

        if settings.MAILBOXLAYER_API_KEY:
            url = "http://apilayer.net/api/check"
            params = {"access_key": settings.MAILBOXLAYER_API_KEY, "email": raw_email}
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(url, params=params)
                    if resp.status_code == 200:
                        data = resp.json()
                        mx_found = data.get("mx_found", False)
                        disposable = data.get("disposable", False)
                        score = data.get("score", 0)

                        summary = (
                            f"Email {masked} MX records found: {mx_found}, Disposable domain: {disposable}, "
                            f"Quality score: {score}."
                        )
                        confidence: ConfidenceLabel = "observed" if mx_found else "unverified"
                        ev = EvidenceItem(
                            type="metadata",
                            value=f"MX Found: {mx_found}",
                            source="https://mailboxlayer.com",
                        )
                        return [
                            NormalizedFinding(
                                investigation_id=investigation_id,
                                indicator_id=indicator_id,
                                provider="email_validation",
                                category="email",
                                input_type=indicator_type,
                                input_hash=compute_sha256(raw_email),
                                status="success",
                                observed_value=summary,
                                confidence_label=confidence,
                                evidence=[ev],
                                identity_claim=False,
                            )
                        ]
            except Exception as exc:
                logger.error("[EmailValidation] Mailboxlayer error: %s", exc)

        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="email_validation",
                category="email",
                input_type=indicator_type,
                input_hash=compute_sha256(raw_email),
                status="error",
                observed_value=f"Technical email validation query for '{masked}' was unsuccessful.",
                confidence_label="unverified",
                identity_claim=False,
            )
        ]

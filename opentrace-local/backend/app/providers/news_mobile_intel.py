"""
OpenTrace Local — News & Mobile Intelligence API Provider (Mediastack & BeVigil).

Queries Mediastack API for public news articles and BeVigil API for public mobile app metadata.
Strict constraints:
- No credential extraction or secret discovery from third-party apps.
- No unauthorized testing or exploitation.
- Preserves public source links and timestamps.
"""

from __future__ import annotations

import logging

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import ConfidenceLabel, EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


class NewsMobileIntelProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="news_mobile_intel",
        name="Public News & Mobile App Metadata Intelligence",
        category="news_mobile",
        supported_indicators=["domain", "url", "username"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://mediastack.com/documentation",
        terms_url="https://mediastack.com/terms",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries public news aggregators and public app store metadata.",
        limitations="Public news articles and mobile app listings only; does not provide private application secrets.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(
            (settings.MEDIASTACK_API_KEY and len(settings.MEDIASTACK_API_KEY.strip()) > 5)
            or (settings.BEVIGIL_API_KEY and len(settings.BEVIGIL_API_KEY.strip()) > 5)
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
                    provider="news_mobile_intel",
                    category="news",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="News/Mobile intel API key not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        query_str = indicator_value.strip()

        if settings.MEDIASTACK_API_KEY:
            url = "http://api.mediastack.com/v1/news"
            params = {"access_key": settings.MEDIASTACK_API_KEY, "keywords": query_str, "limit": "5"}
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(url, params=params)
                    if resp.status_code == 200:
                        data = resp.json()
                        articles = data.get("data", [])
                        count = len(articles)
                        titles = [a.get("title") for a in articles[:3] if a.get("title")]

                        summary = f"Mediastack News returned {count} public news articles for '{query_str}'."
                        if titles:
                            summary += f" Top headlines: {'; '.join(titles)}."

                        confidence: ConfidenceLabel = "observed" if count > 0 else "possible_lead"
                        ev = EvidenceItem(
                            type="url",
                            value=articles[0].get("url") if articles else "https://mediastack.com",
                            source="https://mediastack.com",
                        )
                        return [
                            NormalizedFinding(
                                investigation_id=investigation_id,
                                indicator_id=indicator_id,
                                provider="news_mobile_intel",
                                category="news",
                                input_type=indicator_type,
                                input_hash=compute_sha256(query_str),
                                status="success",
                                observed_value=summary,
                                confidence_label=confidence,
                                evidence=[ev],
                                identity_claim=False,
                            )
                        ]
            except Exception as exc:
                logger.error("[NewsMobileIntel] Mediastack error: %s", exc)

        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="news_mobile_intel",
                category="news",
                input_type=indicator_type,
                input_hash=compute_sha256(query_str),
                status="error",
                observed_value=f"Public news intelligence query for '{query_str}' was unsuccessful.",
                confidence_label="unverified",
                identity_claim=False,
            )
        ]

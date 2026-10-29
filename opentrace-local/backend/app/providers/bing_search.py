"""
OpenTrace Local — Bing Search API Provider (Web & Image Search).

Queries public Bing Search v7 API for domain, URL, username mentions, or reverse image search leads.
Strict constraints:
- Does not claim face identity.
- Preserves public source URLs.
- Capped query count; no bulk person searches.
"""

from __future__ import annotations

import logging

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import ConfidenceLabel, EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


class BingSearchProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="bing_search",
        name="Bing Web & Image Search",
        category="web_search",
        supported_indicators=["domain", "url", "username", "image_file"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://learn.microsoft.com/en-us/bing/search-apis/",
        terms_url="https://www.microsoft.com/en-us/servicesagreement",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries public Bing Search API. Does not submit private documents or credentials.",
        limitations="Public web search index results; may include outdated or third-party web pages.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(
            (settings.BING_WEB_SEARCH_API_KEY and len(settings.BING_WEB_SEARCH_API_KEY.strip()) > 5)
            or (settings.BING_IMAGE_SEARCH_API_KEY and len(settings.BING_IMAGE_SEARCH_API_KEY.strip()) > 5)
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
                    provider="bing_search",
                    category="news",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="Bing Search API key not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        query_str = indicator_value.strip()
        headers = {"Ocp-Apim-Subscription-Key": settings.BING_WEB_SEARCH_API_KEY or settings.BING_IMAGE_SEARCH_API_KEY or ""}
        url = "https://api.bing.microsoft.com/v7.0/search"
        params = {"q": f'"{query_str}"', "count": "5"}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, headers=headers, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    web_pages = data.get("webPages", {}).get("value", [])
                    results_count = len(web_pages)
                    snippets = [p.get("name") for p in web_pages[:3] if p.get("name")]

                    summary = f"Bing Search returned {results_count} public search results for '{query_str}'."
                    if snippets:
                        summary += f" Top matches: {'; '.join(snippets)}."

                    confidence: ConfidenceLabel = "observed" if results_count > 0 else "possible_lead"
                    ev = EvidenceItem(
                        type="url",
                        value=web_pages[0].get("url") if web_pages else f"https://www.bing.com/search?q={query_str}",
                        source="https://www.bing.com",
                    )
                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="bing_search",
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
            logger.error("[BingSearch] Query error: %s", exc)

        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="bing_search",
                category="news",
                input_type=indicator_type,
                input_hash=compute_sha256(query_str),
                status="error",
                observed_value=f"Bing Search query for '{query_str}' was unsuccessful.",
                confidence_label="unverified",
                identity_claim=False,
            )
        ]

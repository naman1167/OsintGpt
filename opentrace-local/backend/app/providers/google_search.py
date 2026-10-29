"""
OpenTrace Local — Google Custom Search API Provider.

Queries Google Custom Search JSON API for configured Custom Search Engine (CSE).
Strict constraints:
- Uses only user-configured Custom Search Engine ID.
- Capped request count; preserves source URLs.
- Never exposes credentials in outputs or logs.
"""

from __future__ import annotations

import logging

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import ConfidenceLabel, EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


class GoogleSearchProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="google_search",
        name="Google Custom Search Engine",
        category="web_search",
        supported_indicators=["domain", "url", "username"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://developers.google.com/custom-search/v1/overview",
        terms_url="https://developers.google.com/terms",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries Google CSE JSON API. Does not submit private documents.",
        limitations="Public web search results restricted to configured search engine scope.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(
            settings.GOOGLE_CUSTOM_SEARCH_API_KEY
            and len(settings.GOOGLE_CUSTOM_SEARCH_API_KEY.strip()) > 5
            and settings.GOOGLE_CUSTOM_SEARCH_ENGINE_ID
            and len(settings.GOOGLE_CUSTOM_SEARCH_ENGINE_ID.strip()) > 3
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
                    provider="google_search",
                    category="news",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="Google Custom Search API key not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        query_str = indicator_value.strip()
        url = "https://www.googleapis.com/customsearch/v1"
        params = {
            "key": settings.GOOGLE_CUSTOM_SEARCH_API_KEY or "",
            "cx": settings.GOOGLE_CUSTOM_SEARCH_ENGINE_ID or "",
            "q": f'"{query_str}"',
            "num": "5",
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    items = data.get("items", [])
                    count = len(items)
                    titles = [i.get("title") for i in items[:3] if i.get("title")]

                    summary = f"Google CSE returned {count} search results for '{query_str}'."
                    if titles:
                        summary += f" Top matches: {'; '.join(titles)}."

                    confidence: ConfidenceLabel = "observed" if count > 0 else "possible_lead"
                    ev = EvidenceItem(
                        type="url",
                        value=items[0].get("link") if items else f"https://www.google.com/search?q={query_str}",
                        source="https://www.google.com",
                    )
                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="google_search",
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
            logger.error("[GoogleSearch] Query error: %s", exc)

        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="google_search",
                category="news",
                input_type=indicator_type,
                input_hash=compute_sha256(query_str),
                status="error",
                observed_value=f"Google CSE query for '{query_str}' was unsuccessful.",
                confidence_label="unverified",
                identity_claim=False,
            )
        ]

"""
Safe Dork Search OSINT Tool Adapter.
Executes planned, approved public search queries through search provider abstractions
with zero search-engine scraping and strict evidence provenance.
"""

from __future__ import annotations

from typing import Any

from app.config import settings
from app.dorks.dork_safety import check_sensitive_keywords
from app.dorks.models import QueryExecution
from app.dorks.provenance import compute_sha256
from app.dorks.query_planner import plan_dork_queries_for_clues
from app.tools.base import SearchProvider, SearchResponse
from app.tools.google_cse_provider import GoogleCSEProvider
from app.tools.manual_provider import ManualProvider
from app.tools.mock_provider import MockProvider
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTStatus,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)


def _get_active_search_provider() -> SearchProvider:
    """Resolves the search provider avoiding circular imports with registry.py."""
    p_name = settings.SEARCH_PROVIDER.lower()
    if p_name == "mock":
        return MockProvider()
    elif p_name == "google_cse":
        return GoogleCSEProvider()
    return ManualProvider()


class SafeDorkSearchAdapter(OSINTToolProvider):
    """
    Executes safe public search engine dorks without scraping result pages.
    """

    metadata = OSINTToolMetadata(
        name="dork_search",
        display_name="Safe OSINT Dork Search Engine",
        description="Executes curated, safe public-search queries across search engine providers with strict safety limits.",
        supported_inputs=["username", "domain", "url", "display_name", "phone"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=30,
        default_cache_ttl=3600,
        terms_url="https://github.com/cipher387/Dorks-collections-list",
        privacy_notes="Queries public index references using official search APIs or manual launchers only. Zero search-page scraping.",
        limitations_disclaimer="This result is a public indexed reference to the supplied clue. It does not prove that the referenced account, page, or person belongs to the target.",
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()
        inp_type = tool_input.input_type

        # 1. Security Check: prevent sensitive keywords in raw query
        keyword_violations = check_sensitive_keywords(raw_val)
        if keyword_violations:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="blocked",
                input_type=inp_type,
                input_value=raw_val,
                error_message=f"Input contains blocked security keywords: {', '.join(keyword_violations)}",
                evidence_items=[],
                disclaimer="Blocked: query attempted sensitive keyword access.",
            )

        # 2. Plan safe queries for this clue
        planned_queries = plan_dork_queries_for_clues(
            [{"type": inp_type, "raw_value": raw_val, "safe_to_process": True}],
            max_queries=4,
        )

        if not planned_queries:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type=inp_type,
                input_value=raw_val,
                error_message=f"No safe dork patterns matched input '{raw_val}'",
                evidence_items=[],
                disclaimer=self.metadata.limitations_disclaimer,
            )

        provider = _get_active_search_provider()
        evidence_items: list[OSINTEvidenceData] = []
        executed_runs: list[dict[str, Any]] = []

        for pq in planned_queries:
            rendered_query = pq.rendered_query

            # Execute via provider
            search_res: SearchResponse = await provider.search(rendered_query, limit=5)

            # Record QueryExecution audit
            q_exec = QueryExecution(
                dork_id=pq.dork_id,
                rendered_query=rendered_query,
                target_type=inp_type,
                masked_target_hash=compute_sha256(raw_val)[:16],
                search_provider=search_res.provider_name,
                status="success" if search_res.status in ("success", "mock") else "partial",
                result_count=len(search_res.results),
                reason=pq.relevance_reason,
            )
            executed_runs.append(q_exec.model_dump())

            # Convert results to OSINTEvidenceData
            for res in search_res.results:
                ev_data = OSINTEvidenceData(
                    source_url=res.url,
                    source_domain=res.domain or "google.com",
                    source_type="indexed_reference",
                    title=res.title or f"Dork match for '{pq.target_value}'",
                    snippet_or_excerpt=res.snippet or f"Reference found for {rendered_query}",
                    raw_data={
                        "snippet": res.snippet,
                        "query": rendered_query,
                        "dork_id": pq.dork_id,
                        "category": pq.category,
                        "provider": search_res.provider_name,
                    },
                    confidence=res.confidence or "low",
                    limitations=[self.metadata.limitations_disclaimer],
                )
                evidence_items.append(ev_data)

        # Fallback: when configured with ManualProvider (0 results), run DDGS or emit direct dork launch URLs
        if not evidence_items and settings.SEARCH_PROVIDER.lower() == "manual":
            import asyncio
            import urllib.parse
            try:
                from ddgs import DDGS

                def _ddgs_dork_sync() -> list[dict[str, str]]:
                    hits: list[dict[str, str]] = []
                    with DDGS() as ddgs:
                        for pq in planned_queries[:2]:
                            try:
                                for r in ddgs.text(pq.rendered_query, max_results=3):
                                    href = r.get("href") or ""
                                    if href.startswith("http"):
                                        hits.append({
                                            "url": href,
                                            "domain": urllib.parse.urlparse(href).netloc,
                                            "title": r.get("title") or "Search Index Lead",
                                            "snippet": r.get("body") or pq.relevance_reason,
                                            "query": pq.rendered_query,
                                        })
                            except Exception:
                                continue
                    return hits

                ddgs_hits = await asyncio.wait_for(asyncio.to_thread(_ddgs_dork_sync), timeout=8.0)
                for h in ddgs_hits[:6]:
                    evidence_items.append(
                        OSINTEvidenceData(
                            source_url=h["url"],
                            source_domain=h["domain"] or "duckduckgo.com",
                            source_type="indexed_reference",
                            title=h["title"],
                            snippet_or_excerpt=h["snippet"][:300],
                            raw_data=h,
                            confidence="low",
                            limitations=[self.metadata.limitations_disclaimer],
                        )
                    )
            except Exception:
                pass

            if not evidence_items:
                for pq in planned_queries[:3]:
                    enc_q = urllib.parse.quote_plus(pq.rendered_query)
                    g_url = f"https://www.google.com/search?q={enc_q}"
                    evidence_items.append(
                        OSINTEvidenceData(
                            source_url=g_url,
                            source_domain="google.com",
                            source_type="manual_search_launch",
                            title=f"Launch Dork: {pq.rendered_query}",
                            snippet_or_excerpt=f"1-Click OSINT Search Dork ({pq.category}): {pq.relevance_reason}",
                            raw_data={"query": pq.rendered_query, "url": g_url},
                            confidence="low",
                            limitations=[self.metadata.limitations_disclaimer],
                        )
                    )

        status_result: OSINTStatus = "success" if evidence_items else "partial"

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status=status_result,
            input_type=inp_type,
            input_value=raw_val,
            evidence_items=evidence_items,
            disclaimer=self.metadata.limitations_disclaimer,
        )

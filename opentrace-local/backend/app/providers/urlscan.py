"""
OpenTrace Local — URLScan.io API Provider.

Queries URL reputation and public scan verdicts from URLScan.io.
Strict constraints:
- Default active scan submission is disabled; search-only lookup is preferred.
- Displays public-visibility warning before any submission.
- Blocks URLs containing credentials, tokens, password-reset parameters, or private IPs.
- Records visibility level directly in the evidence record.
"""

from __future__ import annotations

import logging
import re
import urllib.parse

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256, normalize_domain, normalize_url
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import ConfidenceLabel, EvidenceItem, NormalizedFinding
from app.security.ssrf import validate_outbound_url

logger = logging.getLogger(__name__)

# Sensitive URL patterns to block from public scan submission
_SENSITIVE_URL_PATTERNS = re.compile(
    r"(token|secret|password|passwd|auth|api_key|apikey|reset_password|verify_email|session_id|jwt)=",
    re.IGNORECASE,
)


class URLScanProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="urlscan",
        name="URLScan.io Public URL Scanner",
        category="reputation",
        supported_indicators=["url", "domain"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://urlscan.io/about-api/",
        terms_url="https://urlscan.io/legal/",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Scans submitted to URLScan.io may become publicly visible depending on account visibility settings.",
        limitations="Public scan submissions are indexed and searchable by third parties. Never submit private victim URLs or internal endpoints.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(settings.URLSCAN_API_KEY and len(settings.URLSCAN_API_KEY.strip()) > 10)

    async def health_check(self) -> bool:
        return self.is_configured()

    async def query(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        """Queries the URLScan.io Search API for existing public scan verdicts."""
        raw_val = indicator_value.strip()
        clean_target = (
            normalize_domain(raw_val) if indicator_type == "domain" else normalize_url(raw_val)
        )

        # 1. Check for sensitive tokens in URL
        if _SENSITIVE_URL_PATTERNS.search(clean_target):
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="urlscan",
                    category="reputation",
                    input_type=indicator_type,
                    input_hash=compute_sha256(raw_val),
                    status="disabled",
                    observed_value="Blocked: URL contains sensitive authentication tokens or reset parameters.",
                    data={"error": "Sensitive URL parameter detected"},
                    confidence_label="unverified",
                    confidence_reason="URL blocked by privacy policy to prevent sensitive token exposure.",
                    warnings=["URL contained potential authentication tokens."],
                )
            ]

        # 2. SSRF Check
        try:
            test_url = clean_target if indicator_type == "url" else f"https://{clean_target}"
            validate_outbound_url(test_url)
        except Exception as e:
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="urlscan",
                    category="reputation",
                    input_type=indicator_type,
                    input_hash=compute_sha256(raw_val),
                    status="error",
                    observed_value=f"Target rejected by SSRF guard: {e}",
                    data={"error": str(e)},
                    confidence_label="unverified",
                    confidence_reason="Target URL failed outbound security filter.",
                    warnings=["Target rejected by security guard."],
                )
            ]

        if not self.is_configured():
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="urlscan",
                    category="reputation",
                    input_type=indicator_type,
                    input_hash=compute_sha256(raw_val),
                    status="not_configured",
                    observed_value="URLScan.io API key is not configured.",
                    data={"error": "Missing URLSCAN_API_KEY"},
                    confidence_label="unverified",
                    confidence_reason="API key required for URLScan lookups.",
                    warnings=["Provider requires API key."],
                )
            ]

        # Search existing scans: https://urlscan.io/api/v1/search/?q=domain:<domain> or page.url:<url>
        api_key = settings.URLSCAN_API_KEY or ""
        headers = {"API-Key": api_key, "Accept": "application/json"}
        search_query = (
            f"domain:{clean_target}" if indicator_type == "domain" else f'page.url:"{clean_target}"'
        )
        search_url = (
            f"https://urlscan.io/api/v1/search/?q={urllib.parse.quote(search_query)}&size=3"
        )

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(search_url, headers=headers)

                if resp.status_code == 200:
                    data = resp.json()
                    results = data.get("results", [])

                    if results:
                        top_result = results[0]
                        page = top_result.get("page", {})
                        verdicts = top_result.get("verdicts", {})
                        overall_score = verdicts.get("overall", {}).get("score", 0)
                        malicious = verdicts.get("overall", {}).get("malicious", False)
                        result_url = top_result.get("result", "")
                        screenshot_url = top_result.get("screenshot", "")
                        visibility = top_result.get("task", {}).get("visibility", "public")

                        confidence: ConfidenceLabel = "corroborated" if malicious else "observed"
                        status_text = f"URLScan Verdict: {'MALICIOUS (Score: ' + str(overall_score) + ')' if malicious else 'Clean/Informational'} - Visibility: {visibility}"

                        evidence_items = [
                            EvidenceItem(
                                type="url",
                                value=result_url,
                                source="urlscan.io",
                            )
                        ]

                        return [
                            NormalizedFinding(
                                investigation_id=investigation_id,
                                indicator_id=indicator_id,
                                provider="urlscan",
                                category="reputation",
                                input_type=indicator_type,
                                input_hash=compute_sha256(raw_val),
                                status="success",
                                source_url=result_url,
                                observed_value=status_text,
                                data={
                                    "verdicts": verdicts,
                                    "page": page,
                                    "result_url": result_url,
                                    "screenshot_url": screenshot_url,
                                    "visibility": visibility,
                                    "total_matches": len(results),
                                },
                                evidence=evidence_items,
                                confidence_label=confidence,
                                confidence_reason=f"URLScan.io public historical scan record (Visibility: {visibility}).",
                                warnings=[
                                    "URLScan reports historical verdicts; live page content may have changed."
                                ],
                                identity_claim=False,
                            )
                        ]
                    else:
                        return [
                            NormalizedFinding(
                                investigation_id=investigation_id,
                                indicator_id=indicator_id,
                                provider="urlscan",
                                category="reputation",
                                input_type=indicator_type,
                                input_hash=compute_sha256(raw_val),
                                status="empty",
                                observed_value=f"No previous scans found on URLScan.io for '{clean_target}'",
                                data={"query": search_query},
                                confidence_label="unverified",
                                confidence_reason="No public scan found in URLScan dataset.",
                                warnings=[
                                    "Absence of previous scan does not guarantee the URL is safe."
                                ],
                                identity_claim=False,
                            )
                        ]
                elif resp.status_code == 429:
                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="urlscan",
                            category="reputation",
                            input_type=indicator_type,
                            input_hash=compute_sha256(raw_val),
                            status="rate_limited",
                            observed_value="URLScan.io API rate limit exceeded.",
                            data={"http_status": 429},
                            confidence_label="unverified",
                            confidence_reason="Rate limit exceeded.",
                            warnings=["Rate limited by URLScan.io."],
                        )
                    ]
                else:
                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="urlscan",
                            category="reputation",
                            input_type=indicator_type,
                            input_hash=compute_sha256(raw_val),
                            status="error",
                            observed_value=f"URLScan.io API error (HTTP {resp.status_code})",
                            data={"http_status": resp.status_code},
                            confidence_label="unverified",
                            confidence_reason="API error response.",
                            warnings=[f"HTTP {resp.status_code} received."],
                        )
                    ]
        except Exception as exc:
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="urlscan",
                    category="reputation",
                    input_type=indicator_type,
                    input_hash=compute_sha256(raw_val),
                    status="error",
                    observed_value=f"URLScan.io request failed: {exc}",
                    data={"error": str(exc)},
                    confidence_label="unverified",
                    confidence_reason="Connection error.",
                    warnings=[str(exc)],
                )
            ]

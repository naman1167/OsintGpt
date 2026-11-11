import asyncio
from typing import Any

import httpx

from app.config import settings
from app.tools.adapters.cache import get_osint_cached_response, set_osint_cached_response
from app.tools.adapters.url_threat_base import URLThreatResult
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

URLHAUS_API_URL_ENDPOINT = "https://urlhaus-api.abuse.ch/v1/url/"
URLHAUS_API_PAYLOAD_ENDPOINT = "https://urlhaus-api.abuse.ch/v1/payload/"


class URLhausAdapter(OSINTToolProvider):
    """
    Defensive, passive threat reputation adapter for abuse.ch URLhaus.
    Queries community-reported malware and malicious URL telemetry
    with zero file upload, zero malware download, and zero automated submissions.
    """

    metadata = OSINTToolMetadata(
        name="urlhaus_lookup",
        display_name="abuse.ch URLhaus Threat Intelligence",
        description="Passive query of community-reported malware distribution URLs and payload hashes via official URLhaus API.",
        supported_inputs=["url", "hash"],
        risk_level="medium",
        required_api_keys=[],
        rate_limit_per_minute=60,
        default_cache_ttl=86400,
        terms_url="https://urlhaus.abuse.ch/api/",
        privacy_notes="Queries exact normalized URL or file hash against public threat database. Strictly no file uploads or submissions.",
        limitations_disclaimer="URLhaus data represents crowdsourced threat telemetry. Absence of an indicator does not prove safety, and presence does not identify the operator's real-world identity.",
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        # 1. Check enabled state
        if not getattr(settings, "ENABLE_URLHAUS", False):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="disabled",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message="URLhaus threat intelligence is disabled. Enable ENABLE_URLHAUS=true in settings.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 2. Check confirmation gate
        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_checked",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message="User confirmation is required before querying external threat intelligence APIs.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        is_hash = len(raw_val) in (32, 40, 64) and all(
            c in "0123456789abcdefABCDEF" for c in raw_val
        )
        query_type = "hash" if is_hash else "url"

        # 3. Check Cache
        cache_key = f"urlhaus:{query_type}:{raw_val.lower()}"
        cached_data = get_osint_cached_response(cache_key, settings.SEARCH_CACHE_TTL)
        if cached_data is not None:
            return self._parse_urlhaus_response(raw_val, query_type, cached_data, cached=True)

        # 4. Query URLhaus API
        endpoint = URLHAUS_API_PAYLOAD_ENDPOINT if is_hash else URLHAUS_API_URL_ENDPOINT
        req_data = (
            {"sha256_hash": raw_val}
            if len(raw_val) == 64
            else ({"md5_hash": raw_val} if len(raw_val) == 32 else {"url": raw_val})
        )

        headers = {"User-Agent": "FraudTrace-OSINT/1.0 (Passive Threat Intelligence)"}
        api_key = getattr(settings, "URLHAUS_API_KEY", None)
        if api_key:
            headers["Auth-Key"] = api_key

        retries = 2
        attempt = 0
        response_data: dict[str, Any] | None = None

        while attempt <= retries:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(endpoint, data=req_data, headers=headers)
                    if resp.status_code == 200:
                        try:
                            response_data = resp.json()
                            break
                        except Exception:
                            return OSINTToolOutput(
                                provider_name=self.metadata.name,
                                status="error",
                                input_type=tool_input.input_type,
                                input_value=raw_val,
                                error_message="Malformed JSON response received from URLhaus API.",
                                disclaimer=self.metadata.limitations_disclaimer,
                            )
                    elif resp.status_code == 429:
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="quota_exceeded",
                            input_type=tool_input.input_type,
                            input_value=raw_val,
                            error_message="URLhaus rate limit exceeded (HTTP 429).",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
                    elif resp.status_code in (401, 403):
                        # Fallback cleanly to public unauthenticated urlscan.io passive threat search
                        fallback_res = await self._fallback_urlscan_search(raw_val, query_type, tool_input.input_type)
                        if fallback_res is not None:
                            return fallback_res
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="not_configured",
                            input_type=tool_input.input_type,
                            input_value=raw_val,
                            error_message="URLhaus Auth-Key not configured (abuse.ch now requires URLHAUS_API_KEY).",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
                    elif resp.status_code >= 500:
                        attempt += 1
                        if attempt <= retries:
                            await asyncio.sleep(1.5**attempt)
                        continue
                    else:
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="error",
                            input_type=tool_input.input_type,
                            input_value=raw_val,
                            error_message=f"URLhaus API returned HTTP {resp.status_code}.",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
            except httpx.TimeoutException:
                attempt += 1
                if attempt <= retries:
                    await asyncio.sleep(1.5**attempt)
            except Exception as e:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="error",
                    input_type=tool_input.input_type,
                    input_value=raw_val,
                    error_message=f"Network error querying URLhaus: {e!s}",
                    disclaimer=self.metadata.limitations_disclaimer,
                )

        if response_data is None:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="timeout",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message="URLhaus request timed out after multiple attempts.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # Cache valid response
        set_osint_cached_response(cache_key, self.metadata.name, response_data)

        return self._parse_urlhaus_response(raw_val, query_type, response_data, cached=False)

    def _parse_urlhaus_response(
        self,
        target_val: str,
        query_type: str,
        data: dict[str, Any],
        cached: bool,
    ) -> OSINTToolOutput:
        query_status = data.get("query_status", "").lower()

        if query_status == "no_results":
            threat_res = URLThreatResult(
                query_target=target_val,
                query_type=query_type,  # type: ignore[arg-type]
                threat_found=False,
                threat_type=None,
                vendor_tags=[],
                source_url="https://urlhaus.abuse.ch",
                confidence="low",
                limitations=[
                    self.metadata.limitations_disclaimer,
                    "Absence from URLhaus database does not verify that a URL or file is safe.",
                ],
                status="success",
            )
            ev = OSINTEvidenceData(
                source_url="https://urlhaus.abuse.ch",
                source_domain="urlhaus.abuse.ch",
                source_type="threat_intelligence",
                title=f"URLhaus Reputation: Clean / Not Listed ({target_val[:30]})",
                snippet_or_excerpt=f"Target: {target_val} | URLhaus Status: No threat records found.",
                raw_data=threat_res.model_dump(),
                normalized_fields={
                    "target": target_val,
                    "query_type": query_type,
                    "threat_found": False,
                    "query_status": "no_results",
                },
                confidence="low",
                limitations=threat_res.limitations,
            )
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                tool_version="1.0.0",
                status="success",
                input_type=query_type,
                input_value=target_val,
                evidence_items=[ev],
                cached=cached,
                disclaimer=self.metadata.limitations_disclaimer,
            )

        elif query_status == "ok":
            threat_type = data.get("threat") or data.get("signature") or "malware_distribution"
            tags = data.get("tags") or []
            if not isinstance(tags, list):
                tags = []
            # Prompt injection defense: ensure tags and strings are treated as pure data
            clean_tags = [str(t)[:50] for t in tags]
            urlhaus_ref = data.get("urlhaus_reference") or "https://urlhaus.abuse.ch"
            first_seen = data.get("date_added")
            url_status = data.get("url_status")
            reporter = data.get("reporter")

            threat_res = URLThreatResult(
                query_target=target_val,
                query_type=query_type,  # type: ignore[arg-type]
                threat_found=True,
                threat_type=str(threat_type),
                vendor_tags=clean_tags,
                first_seen=str(first_seen) if first_seen else None,
                urlhaus_status=str(url_status) if url_status else None,
                reporter=str(reporter) if reporter else None,
                source_url=str(urlhaus_ref),
                confidence="high",
                limitations=[
                    self.metadata.limitations_disclaimer,
                    "Telemetry reflects community malware reporting; does not prove operator's legal identity.",
                ],
                status="success",
            )

            snippet = f"MALICIOUS THREAT DETECTED: {threat_type} | Tags: {', '.join(clean_tags) if clean_tags else 'None'} | Status: {url_status or 'N/A'}"

            ev = OSINTEvidenceData(
                source_url=str(urlhaus_ref),
                source_domain="urlhaus.abuse.ch",
                source_type="threat_intelligence",
                title=f"URLhaus Threat Alert: {threat_type} ({target_val[:30]})",
                snippet_or_excerpt=snippet,
                raw_data=threat_res.model_dump(),
                normalized_fields={
                    "target": target_val,
                    "query_type": query_type,
                    "threat_found": True,
                    "threat_type": threat_type,
                    "tags": clean_tags,
                    "url_status": url_status,
                    "first_seen": first_seen,
                },
                confidence="high",
                limitations=threat_res.limitations,
            )

            return OSINTToolOutput(
                provider_name=self.metadata.name,
                tool_version="1.0.0",
                status="success",
                input_type=query_type,
                input_value=target_val,
                evidence_items=[ev],
                cached=cached,
                disclaimer=self.metadata.limitations_disclaimer,
            )

        else:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type=query_type,
                input_value=target_val,
                error_message=f"URLhaus query returned status: '{query_status}'.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

    async def _fallback_urlscan_search(
        self, raw_val: str, query_type: str, input_type: str
    ) -> OSINTToolOutput | None:
        """Fallback to public unauthenticated urlscan.io passive threat index."""
        import urllib.parse

        if query_type == "hash":
            q = f"hash:{raw_val}"
        else:
            parsed = urllib.parse.urlparse(raw_val if "://" in raw_val else f"https://{raw_val}")
            host = (parsed.netloc or parsed.path.split("/")[0]).strip()
            q = f"domain:{host}" if host else raw_val

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.get(
                    "https://urlscan.io/api/v1/search/",
                    params={"q": q, "size": 5},
                    headers={"User-Agent": "FraudTrace-OSINT/1.0"},
                )
                if r.status_code != 200:
                    return None
                data = r.json()
                results = data.get("results", []) or []
                total = int(data.get("total", len(results)))

                malicious_hits = [
                    res for res in results
                    if (res.get("verdicts") or {}).get("overall", {}).get("malicious")
                ]
                snippet = (
                    f"URLhaus Auth-Key unset; fell back to urlscan.io passive search for '{q}'. "
                    f"Total indexed scans: {total} | Malicious verdicts in recent sample: {len(malicious_hits)}."
                )
                ev = OSINTEvidenceData(
                    source_url=f"https://urlscan.io/search/#{urllib.parse.quote(q)}",
                    source_domain="urlscan.io",
                    source_type="threat_intelligence",
                    title=f"Passive Threat Scan ({'MALICIOUS' if malicious_hits else 'CLEAN/OBSERVED'}): {raw_val[:35]}",
                    snippet_or_excerpt=snippet,
                    raw_data={"query": q, "total": total, "malicious_sample_count": len(malicious_hits)},
                    normalized_fields={
                        "target": raw_val,
                        "threat_found": len(malicious_hits) > 0,
                        "urlscan_total": total,
                        "provider": "urlscan.io_fallback",
                    },
                    confidence="medium" if malicious_hits else "low",
                    limitations=[self.metadata.limitations_disclaimer],
                )
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    tool_version="1.0.0",
                    status="success",
                    input_type=input_type,
                    input_value=raw_val,
                    evidence_items=[ev],
                    disclaimer=self.metadata.limitations_disclaimer,
                )
        except Exception:
            return None

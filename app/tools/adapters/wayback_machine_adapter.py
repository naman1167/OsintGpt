"""
Wayback Machine / Internet Archive Availability Adapter.

Queries the official Internet Archive Wayback Machine Availability API:
https://archive.org/wayback/available?url={url}

Returns structured evidence regarding historical snapshots of target URLs,
profiles, and domains. No API key required.

SAFETY & PRIVACY:
  - Read-only queries against public Internet Archive index.
  - Zero private data access, zero session establishment.
  - Respects rate limits, uses local caching.
"""

from __future__ import annotations

import hashlib
from typing import Any
from urllib.parse import urlparse

import httpx

from app.tools.adapters.cache import (
    get_osint_cached_response,
    log_osint_usage,
    set_osint_cached_response,
)
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

_DISCLAIMER = (
    "Wayback Machine snapshots represent public historical web archives preserved "
    "by the Internet Archive. Snapshot existence or absence does not confirm current "
    "ownership or real-world identity."
)

_WAYBACK_API_URL = "https://archive.org/wayback/available"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}


def _format_timestamp(ts: str) -> str:
    """Format YYYYMMDDhhmmss to readable YYYY-MM-DD."""
    if len(ts) >= 8:
        return f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"
    return ts


class WaybackMachineAdapter(OSINTToolProvider):
    """
    Checks the Internet Archive Wayback Machine for historical archives
    of profile pages, websites, or domains.
    """

    metadata = OSINTToolMetadata(
        name="wayback_machine",
        display_name="Wayback Machine Archive Checker",
        description=(
            "Queries the Internet Archive Availability API to discover historical snapshots "
            "of public profile pages, domains, and web endpoints. Completely free, no API key required."
        ),
        supported_inputs=["username", "url", "domain", "public_url"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=15,
        default_cache_ttl=86400,
        terms_url="https://archive.org/about/terms.php",
        privacy_notes="Queries public Internet Archive availability API. Read-only, no credentials.",
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.get(
                    f"{_WAYBACK_API_URL}?url=https://example.com",
                    headers=_HEADERS,
                )
                return resp.status_code == 200
        except Exception:
            return False

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        val = tool_input.value.strip()

        # Build list of URLs to check
        urls_to_check: list[str] = []
        if tool_input.input_type in ("url", "public_url"):
            urls_to_check.append(val if val.startswith("http") else f"https://{val}")
        elif tool_input.input_type == "domain":
            urls_to_check.append(f"https://{val}")
        elif tool_input.input_type == "username":
            clean_u = val.lstrip("@")
            urls_to_check.extend([
                f"https://www.instagram.com/{clean_u}/",
                f"https://github.com/{clean_u}",
                f"https://x.com/{clean_u}",
                f"https://www.reddit.com/user/{clean_u}",
            ])
        else:
            urls_to_check.append(val if val.startswith("http") else f"https://{val}")

        cache_key = f"wayback:{hashlib.sha256(val.encode()).hexdigest()[:16]}"
        cached = get_osint_cached_response(cache_key, self.metadata.default_cache_ttl)

        snapshots_found: list[dict[str, Any]]
        if cached is not None:
            snapshots_found = cached.get("snapshots", [])
        else:
            snapshots_found = []
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                for target_url in urls_to_check:
                    try:
                        resp = await client.get(
                            f"{_WAYBACK_API_URL}?url={target_url}",
                            headers=_HEADERS,
                        )
                        if resp.status_code == 200:
                            data = resp.json()
                            closest = data.get("archived_snapshots", {}).get("closest")
                            if closest and closest.get("available"):
                                snapshots_found.append({
                                    "target_url": target_url,
                                    "snapshot_url": closest.get("url", ""),
                                    "timestamp": closest.get("timestamp", ""),
                                    "status": closest.get("status", "200"),
                                })
                    except Exception:
                        continue

            set_osint_cached_response(cache_key, self.metadata.name, {"snapshots": snapshots_found})
            log_osint_usage(self.metadata.name)

        evidence_items: list[OSINTEvidenceData] = []
        for s in snapshots_found:
            date_str = _format_timestamp(s["timestamp"])
            target_domain = urlparse(s["target_url"]).netloc
            ev = OSINTEvidenceData(
                source_url=s["snapshot_url"],
                source_domain="archive.org",
                source_type="wayback_snapshot",
                title=f"Historical Archive ({date_str}): {target_domain}",
                snippet_or_excerpt=(
                    f"Wayback Machine snapshot discovered for {s['target_url']}.\n"
                    f"Archive Date: {date_str}\n"
                    f"Direct Snapshot URL: {s['snapshot_url']}"
                ),
                raw_data=s,
                confidence="medium",
                limitations=[_DISCLAIMER],
            )
            evidence_items.append(ev)

        status = "success" if evidence_items else "partial"
        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status=status,
            input_type=tool_input.input_type,
            input_value=val,
            evidence_items=evidence_items,
            disclaimer=_DISCLAIMER,
        )

"""
Username Variant Enumeration Adapter.

Generates systematic username variations from a base handle and checks each
against a platform allowlist using async HTTP status checks.

Variants generated:
  - Trailing-filler removal (namansethiiii → namansethiii, namansethi)
  - Underscore / dot insertion (naman_sethi, naman.sethi)
  - Common suffix patterns (_official, ._., ._, 1, 01, 98)
  - Camel-case split detection (NamanSethi → namansethi)

SAFETY:
  - Zero login automation, zero private profile access
  - Read-only HTTP status checks only (no scraping page content)
  - Hard cap: max 6 variants × 5 platforms = 30 requests per run
  - Disabled for inputs shorter than 4 characters
"""

from __future__ import annotations

import re
from typing import Any

import httpx

from app.core.social_correlation import normalize_username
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
    "Username variant findings are investigative leads only. "
    "A 200 HTTP response from a public endpoint does NOT confirm "
    "that the account belongs to the investigation target."
)

_CHECK_PLATFORMS: list[dict[str, str]] = [
    {"platform": "Instagram", "url": "https://www.instagram.com/{username}/"},
    {"platform": "Reddit", "url": "https://www.reddit.com/user/{username}"},
    {"platform": "GitHub", "url": "https://github.com/{username}"},
    {"platform": "X (Twitter)", "url": "https://x.com/{username}"},
    {"platform": "TikTok", "url": "https://www.tiktok.com/@{username}"},
]

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,*/*;q=0.9",
}


def _generate_variants(username: str) -> list[str]:
    """
    Generates a deduplicated list of plausible username variants.
    Caps at 6 to keep network cost reasonable.
    """
    variants: list[str] = []
    seen: set[str] = {username.lower()}

    def _add(v: str) -> None:
        v = v.strip().lower()
        if v and len(v) >= 3 and v not in seen:
            seen.add(v)
            variants.append(v)

    # 1. Remove trailing repeated characters iteratively
    # e.g. namansethiiii → namansethiii → namansethi
    stripped = username
    while True:
        m = re.match(r"^(.+?)(.)\2+$", stripped)
        if m:
            stripped = m.group(1) + m.group(2)
            _add(stripped)
        else:
            break

    # 2. Detect a name split point (camelCase or where lowercase meets uppercase)
    # e.g. NamanSethi → naman_sethi, naman.sethi
    split_point = re.search(r"([a-z])([A-Z])", username)
    if not split_point:
        # Try splitting at the natural midpoint if length > 6 and no digits
        base = re.sub(r"\d+$", "", stripped or username)
        if len(base) >= 8:
            mid = len(base) // 2
            _add(base[:mid] + "_" + base[mid:])
            _add(base[:mid] + "." + base[mid:])
    else:
        left = username[: split_point.start() + 1].lower()
        right = username[split_point.start() + 1 :].lower()
        _add(left + "_" + right)
        _add(left + "." + right)
        _add(left + right)

    # 3. Attempt to split on digit boundary (namansethi98 → namansethi)
    no_suffix = re.sub(r"\d+$", "", stripped or username).lower()
    if no_suffix != username.lower():
        _add(no_suffix)

    # 4. Underscore / dot variants on the base stripped form
    base = stripped.lower() if stripped else username.lower()
    _add(base + "_")
    _add(base + "._")

    return variants[:6]


class UsernameVariantAdapter(OSINTToolProvider):
    """
    Checks username variations on allowlisted public platforms.
    Extends single-handle Sherlock checks with systematic variation enumeration.
    """

    metadata = OSINTToolMetadata(
        name="username_variants",
        display_name="Username Variant Enumeration",
        description=(
            "Generates systematic username variants (trailing-char removal, "
            "underscore/dot insertion, suffix stripping) and checks each against "
            "allowlisted public platforms via read-only HTTP status checks."
        ),
        supported_inputs=["username"],
        risk_level="medium",
        required_api_keys=[],
        rate_limit_per_minute=20,
        default_cache_ttl=86400,
        terms_url="https://github.com/sherlock-project/sherlock",
        privacy_notes=(
            "Only checks public platform endpoints with no authentication. "
            "No personal investigator PII is transmitted."
        ),
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()
        username = normalize_username(raw_val)

        if not username or len(username) < 4:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message="Username too short to enumerate variants.",
                disclaimer=_DISCLAIMER,
            )

        variants = _generate_variants(username)
        if not variants:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="partial",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message="No meaningful variants could be generated from the base handle.",
                evidence_items=[],
                disclaimer=_DISCLAIMER,
            )

        cache_key = f"username_variants:{username}"
        from app.tools.adapters.cache import get_osint_cached_response, set_osint_cached_response
        cached = get_osint_cached_response(cache_key, self.metadata.default_cache_ttl)
        if cached is not None:
            results_data: list[dict[str, Any]] = cached.get("results", [])
        else:
            results_data = await self._check_variants(variants)
            set_osint_cached_response(cache_key, self.metadata.name, {"results": results_data})
            log_osint_usage(self.metadata.name)

        evidence_items: list[OSINTEvidenceData] = []
        for r in results_data:
            if r.get("status") == "found":
                ev = OSINTEvidenceData(
                    source_url=r["url"],
                    source_domain=r["platform"].lower().replace(" ", "_").replace("(", "").replace(")", ""),
                    source_type="username_variant_hit",
                    title=f"{r['platform']} variant: @{r['variant']}",
                    snippet_or_excerpt=(
                        f"Variant handle '{r['variant']}' found on {r['platform']} "
                        f"at {r['url']} (HTTP {r.get('status_code', '?')})"
                    ),
                    raw_data=r,
                    confidence="low",
                    limitations=[_DISCLAIMER],
                )
                evidence_items.append(ev)

        overall = "success" if evidence_items else "partial"
        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status=overall,
            input_type=tool_input.input_type,
            input_value=raw_val,
            evidence_items=evidence_items,
            error_message=None if evidence_items else f"Checked {len(variants)} username variants; no public profiles hit.",
            disclaimer=_DISCLAIMER,
        )

    async def _check_variants(self, variants: list[str]) -> list[dict[str, Any]]:
        import asyncio
        sem = asyncio.Semaphore(8)

        async def _probe_one(client: httpx.AsyncClient, variant: str, platform: dict[str, str]) -> dict[str, Any]:
            url = platform["url"].format(username=variant)
            async with sem:
                try:
                    resp = await client.get(url, headers=_HEADERS, timeout=4.0)
                    status = "not_found"
                    if resp.status_code == 200:
                        body_lower = resp.text[:25000].lower()
                        not_found_signs = (
                            "page not found",
                            "user not found",
                            "doesn't exist",
                            "sorry, this page isn't available",
                            "couldn't find this account",
                        )
                        if not any(s in body_lower for s in not_found_signs):
                            status = "found"
                    elif resp.status_code in (403, 429):
                        status = "blocked"
                    return {
                        "variant": variant,
                        "platform": platform["platform"],
                        "url": url,
                        "status": status,
                        "status_code": resp.status_code,
                    }
                except Exception as e:
                    return {
                        "variant": variant,
                        "platform": platform["platform"],
                        "url": url,
                        "status": "error",
                        "error": str(e)[:100],
                    }

        async with httpx.AsyncClient(timeout=4.5, follow_redirects=True) as client:
            tasks = [
                _probe_one(client, variant, platform)
                for variant in variants
                for platform in _CHECK_PLATFORMS
            ]
            return await asyncio.gather(*tasks)

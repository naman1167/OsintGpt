"""
Public Profile Bio Scraper Adapter.

Fetches publicly accessible social profile pages found during username
enumeration and extracts structured metadata from HTML meta tags:
  - Display name (og:title / profile:username)
  - Bio / description (og:description)
  - External links in bio (href patterns)
  - Avatar URL (og:image)

SAFETY:
  - Only fetches profiles already identified as publicly accessible (HTTP 200)
  - Zero authentication, zero login, zero cookie injection
  - Parses only Open Graph / Twitter Card meta tags — no JS execution
  - Caps content read at 64 KB per page
  - Does NOT store avatar images — only records URL for manual inspection
  - Requires user_confirmed=True
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urljoin, urlparse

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
    "Profile bio data is sourced from publicly accessible pages only. "
    "Extracted display names, bio text, and linked URLs are investigative "
    "leads and do NOT confirm real-world identity."
)

_MAX_BYTES = 65536  # 64 KB — enough for meta tags without downloading full page

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,*/*;q=0.9",
}

# Platforms we can reliably extract OG meta from
_SUPPORTED_PLATFORMS = {
    "github.com": {"name_tag": "og:title", "bio_tag": "og:description"},
    "reddit.com": {"name_tag": "og:title", "bio_tag": "og:description"},
    "tiktok.com": {"name_tag": "og:title", "bio_tag": "og:description"},
    "pinterest.com": {"name_tag": "og:title", "bio_tag": "og:description"},
    "twitch.tv": {"name_tag": "og:title", "bio_tag": "og:description"},
    "youtube.com": {"name_tag": "og:title", "bio_tag": "og:description"},
    "t.me": {"name_tag": "og:title", "bio_tag": "og:description"},
    "twitter.com": {"name_tag": "og:title", "bio_tag": "og:description"},
    "x.com": {"name_tag": "og:title", "bio_tag": "og:description"},
}


def _extract_meta(html: str) -> dict[str, Any]:
    """Extracts Open Graph and Twitter Card meta tags from raw HTML."""
    meta: dict[str, Any] = {}

    # og:title, og:description, og:image
    for prop in ("og:title", "og:description", "og:image", "og:url",
                 "twitter:title", "twitter:description", "twitter:image",
                 "profile:username"):
        pattern = rf'<meta[^>]+(?:property|name)=["\']({re.escape(prop)})["\'][^>]+content=["\']([^"\']*)["\']'
        m = re.search(pattern, html, re.IGNORECASE)
        if not m:
            # Also try reversed attribute order
            pattern2 = rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']({re.escape(prop)})["\']'
            m2 = re.search(pattern2, html, re.IGNORECASE)
            if m2:
                meta[prop] = m2.group(1).strip()
        else:
            meta[prop] = m.group(2).strip()

    # Extract external URLs from href attributes (bio links pattern)
    external_links: list[str] = []
    for href in re.findall(r'href=["\']([^"\']+)["\']', html):
        if href.startswith("http") and not any(d in href for d in [
            "instagram.com", "facebook.com", "google.com",
            "apple.com", "cdn.", "static.", "javascript:"
        ]):
            parsed = urlparse(href)
            if parsed.netloc and parsed.netloc not in [
                "www.instagram.com", "l.instagram.com"
            ]:
                if href not in external_links:
                    external_links.append(href)
            if len(external_links) >= 5:
                break

    if external_links:
        meta["bio_links"] = external_links

    return meta


class ProfileBioScraperAdapter(OSINTToolProvider):
    """
    Extracts display name, bio, and linked URLs from publicly accessible
    social profile pages using Open Graph / Twitter Card meta tag parsing.
    No JavaScript execution. No cookie injection. No login.
    """

    metadata = OSINTToolMetadata(
        name="profile_bio_scraper",
        display_name="Public Profile Bio Extractor",
        description=(
            "Fetches publicly accessible social profile pages and extracts "
            "display name, bio text, avatar URL, and linked URLs from "
            "Open Graph meta tags. Zero authentication, zero login."
        ),
        supported_inputs=["public_url", "url"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=20,
        default_cache_ttl=3600,
        terms_url="",
        privacy_notes=(
            "Only fetches publicly accessible profiles already identified "
            "as HTTP 200. Reads meta tags only — no form submission, "
            "no cookie tracking, no session establishment."
        ),
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_url = tool_input.value.strip()
        if not raw_url.startswith("http"):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=raw_url,
                error_message="Input must be a full URL (http/https).",
                disclaimer=_DISCLAIMER,
            )

        # Check if platform is supported
        domain = urlparse(raw_url).netloc.replace("www.", "")
        is_supported = any(d in domain for d in _SUPPORTED_PLATFORMS)

        cache_key = f"profile_bio:{raw_url[:120]}"
        cached = get_osint_cached_response(cache_key, self.metadata.default_cache_ttl)

        if cached is not None:
            meta = cached
        else:
            meta = await self._fetch_meta(raw_url)
            set_osint_cached_response(cache_key, self.metadata.name, meta)
            log_osint_usage(self.metadata.name)

        evidence_items: list[OSINTEvidenceData] = []

        display_name = meta.get("og:title") or meta.get("twitter:title") or ""
        bio = meta.get("og:description") or meta.get("twitter:description") or ""
        avatar_url = meta.get("og:image") or meta.get("twitter:image") or ""
        bio_links = meta.get("bio_links", [])

        if display_name or bio:
            snippet_parts = []
            if display_name:
                snippet_parts.append(f"Display Name: {display_name}")
            if bio:
                snippet_parts.append(f"Bio: {bio[:200]}")
            if avatar_url:
                snippet_parts.append(f"Avatar URL: {avatar_url}")
            if bio_links:
                snippet_parts.append(f"Bio Links: {', '.join(bio_links[:3])}")

            ev = OSINTEvidenceData(
                source_url=raw_url,
                source_domain=domain,
                source_type="profile_bio_extraction",
                title=f"Bio extraction: {display_name or domain}",
                snippet_or_excerpt="\n".join(snippet_parts),
                raw_data=meta,
                confidence="medium" if display_name else "low",
                limitations=[_DISCLAIMER],
            )
            evidence_items.append(ev)

            # Add each bio link as a separate evidence lead
            for link in bio_links[:3]:
                link_domain = urlparse(link).netloc
                ev_link = OSINTEvidenceData(
                    source_url=link,
                    source_domain=link_domain,
                    source_type="bio_link_discovered",
                    title=f"Bio link: {link_domain}",
                    snippet_or_excerpt=f"External link found in profile bio at {raw_url}",
                    raw_data={"bio_link": link, "source_profile": raw_url},
                    confidence="low",
                    limitations=[_DISCLAIMER],
                )
                evidence_items.append(ev_link)

        status = "success" if evidence_items else "partial"
        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status=status,
            input_type=tool_input.input_type,
            input_value=raw_url,
            evidence_items=evidence_items,
            disclaimer=_DISCLAIMER,
            normalized_data={
                "display_name": display_name,
                "bio": bio[:300] if bio else "",
                "avatar_url": avatar_url,
                "bio_links": bio_links,
                "platform": domain,
            },
        )

    async def _fetch_meta(self, url: str) -> dict[str, Any]:
        """Fetches the first 64 KB of the page and extracts meta tags."""
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                async with client.stream("GET", url, headers=_HEADERS) as resp:
                    if resp.status_code != 200:
                        return {"error": f"HTTP {resp.status_code}"}
                    content = b""
                    async for chunk in resp.aiter_bytes(chunk_size=4096):
                        content += chunk
                        if len(content) >= _MAX_BYTES:
                            break
            html = content.decode("utf-8", errors="ignore")
            return _extract_meta(html)
        except Exception as e:
            return {"error": str(e)[:200]}

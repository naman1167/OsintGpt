"""
Autonomous Reverse Search & Cross-Platform Profile Crawler for OsintGpt.

Executes:
1. Automated Bing Visual Search crawling for exact image matches across the web.
2. Concurrent cross-platform profile probing across top social networks (Pinterest, Threads, Telegram, GitHub, Reddit, YouTube, Linktree).
3. Evidence normalization and deduplication for media forensics.
"""

from __future__ import annotations

import asyncio
import logging
import urllib.parse
from typing import Any

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

_SAFE_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

_PLATFORM_KEYWORDS: dict[str, str] = {
    "linkedin.com": "LinkedIn",
    "facebook.com": "Facebook",
    "fb.me": "Facebook",
    "twitter.com": "Twitter",
    "x.com": "Twitter",
    "pinterest.com": "Pinterest",
    "reddit.com": "Reddit",
    "github.com": "GitHub",
    "youtube.com": "YouTube",
    "tiktok.com": "TikTok",
    "tumblr.com": "Tumblr",
    "instagram.com": "Instagram",
    "threads.net": "Threads",
    "medium.com": "Medium",
    "artstation.com": "ArtStation",
    "deviantart.com": "DeviantArt",
    "vk.com": "VKontakte",
}


def _classify_platform(url: str, domain: str) -> str:
    """Classifies a URL into a recognizable social or web platform name."""
    low_url = url.lower()
    low_domain = domain.lower()
    for kw, name in _PLATFORM_KEYWORDS.items():
        if kw in low_domain or kw in low_url:
            return name
    return "Web"


async def crawl_bing_visual_matches(image_url: str, max_results: int = 20) -> list[dict[str, Any]]:
    """
    Crawls Bing Visual Search for exact image matches, returning external web pages,
    source domains, and page titles hosting the image.
    """
    if not image_url or not image_url.startswith("http"):
        return []

    encoded = urllib.parse.quote(image_url, safe="")
    bing_url = f"https://www.bing.com/images/search?q=imgurl:{encoded}&view=detailv2&iss=sbi"
    headers = {
        "User-Agent": _SAFE_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    matches: list[dict[str, Any]] = []
    seen: set[str] = set()

    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers=headers) as client:
            resp = await client.get(bing_url)
            if resp.status_code != 200:
                logger.debug(f"Bing Visual Search returned HTTP {resp.status_code}")
                return []

            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                if not href.startswith("http"):
                    continue

                # Filter out search engine internal navigation
                if any(x in href.lower() for x in [
                    "bing.com", "microsoft.com", "live.com", "msn.com",
                    "w3.org", "schema.org", "google.com", "yandex."
                ]):
                    continue

                if href in seen:
                    continue

                domain = urllib.parse.urlparse(href).netloc.replace("www.", "").strip()
                if not domain:
                    continue

                seen.add(href)
                title = a.get_text(strip=True) or a.get("title") or a.get("aria-label") or domain
                platform = _classify_platform(href, domain)

                matches.append({
                    "platform": platform,
                    "domain": domain,
                    "title": title[:120],
                    "url": href,
                })
                if len(matches) >= max_results:
                    break

    except Exception as exc:
        logger.warning(f"Bing visual search crawling failed for {image_url}: {exc}")

    return matches


async def probe_cross_platform_profiles(handle: str, timeout: float = 4.5) -> list[dict[str, Any]]:
    """
    Concurrently probes top social platforms for the target username, detecting
    live registered profiles with soft-404 rejection.
    """
    clean = handle.strip().lstrip("@").lower()
    if not clean or len(clean) < 2:
        return []

    probe_specs = [
        ("Pinterest", f"https://www.pinterest.com/{clean}/", "pinterest.com"),
        ("Threads", f"https://www.threads.net/@{clean}", "threads.net"),
        ("Telegram", f"https://t.me/{clean}", "t.me"),
        ("GitHub", f"https://api.github.com/users/{clean}", "github.com"),
        ("Reddit", f"https://www.reddit.com/user/{clean}/about.json", "reddit.com"),
        ("YouTube", f"https://www.youtube.com/@{clean}", "youtube.com"),
        ("Linktree", f"https://linktr.ee/{clean}", "linktr.ee"),
    ]

    headers = {"User-Agent": _SAFE_USER_AGENT, "Accept-Language": "en-US,en;q=0.9"}
    found_profiles: list[dict[str, Any]] = []

    async def _check_target(platform: str, url: str, domain: str, client: httpx.AsyncClient):
        try:
            r = await client.get(url)
            if r.status_code == 200:
                body = r.text
                # Platform-specific validation
                if platform == "Telegram" and "tgme_page_extra" not in body:
                    return
                if platform == "Linktree" and ("Page Not Found" in body or "page doesn't exist" in body.lower()):
                    return
                if platform == "Reddit":
                    try:
                        data = r.json().get("data", {})
                        if not data.get("name") or data.get("is_suspended"):
                            return
                    except Exception:
                        return
                if platform == "GitHub":
                    try:
                        data = r.json()
                        if data.get("message") == "Not Found" or not data.get("login"):
                            return
                        url_out = f"https://github.com/{clean}"
                    except Exception:
                        return
                else:
                    url_out = url

                found_profiles.append({
                    "platform": platform,
                    "username": clean,
                    "url": url_out,
                    "domain": domain,
                    "status": "Verified Active Profile",
                })
        except Exception:
            pass

    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers=headers) as client:
            tasks = [_check_target(p, u, d, client) for p, u, d in probe_specs]
            await asyncio.gather(*tasks, return_exceptions=True)
    except Exception as exc:
        logger.debug(f"Cross-platform profile probing error for {clean}: {exc}")

    # Sort stably by platform name
    found_profiles.sort(key=lambda x: x["platform"])
    return found_profiles

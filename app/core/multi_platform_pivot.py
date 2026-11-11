"""
Multi-Platform 1-Click Pivot Engine for OsintGpt.

Simultaneously sweeps 10+ major social, developer, and messaging platforms for a given
handle using asynchronous HTTP probes, status checks, and signature detection.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_SAFE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

# Platform probe definitions
PLATFORMS: list[dict[str, Any]] = [
    {
        "name": "GitHub",
        "icon": "🐙",
        "category": "developer",
        "url": "https://github.com/{u}",
        "check_url": "https://api.github.com/users/{u}",
        "type": "api",
    },
    {
        "name": "Reddit",
        "icon": "🤖",
        "category": "social",
        "url": "https://www.reddit.com/user/{u}",
        "check_url": "https://www.reddit.com/user/{u}/about.json",
        "type": "json_sub",
    },
    {
        "name": "Telegram",
        "icon": "✈️",
        "category": "messaging",
        "url": "https://t.me/{u}",
        "check_url": "https://t.me/{u}",
        "type": "telegram_html",
    },
    {
        "name": "X / Twitter",
        "icon": "🐦",
        "category": "social",
        "url": "https://x.com/{u}",
        "check_url": "https://x.com/{u}",
        "type": "status_code",
    },
    {
        "name": "YouTube",
        "icon": "▶️",
        "category": "media",
        "url": "https://www.youtube.com/@{u}",
        "check_url": "https://www.youtube.com/@{u}",
        "type": "youtube_html",
    },
    {
        "name": "Pinterest",
        "icon": "📌",
        "category": "social",
        "url": "https://www.pinterest.com/{u}/",
        "check_url": "https://www.pinterest.com/{u}/",
        "type": "status_code",
    },
    {
        "name": "HackerNews",
        "icon": "🟧",
        "category": "developer",
        "url": "https://news.ycombinator.com/user?id={u}",
        "check_url": "https://hacker-news.firebaseio.com/v0/user/{u}.json",
        "type": "hn_api",
    },
    {
        "name": "Gravatar",
        "icon": "👤",
        "category": "identity",
        "url": "https://en.gravatar.com/{u}",
        "check_url": "https://en.gravatar.com/{u}.json",
        "type": "gravatar_api",
    },
    {
        "name": "TikTok",
        "icon": "🎵",
        "category": "media",
        "url": "https://www.tiktok.com/@{u}",
        "check_url": "https://www.tiktok.com/@{u}",
        "type": "tiktok_html",
    },
    {
        "name": "Steam",
        "icon": "🎮",
        "category": "gaming",
        "url": "https://steamcommunity.com/id/{u}",
        "check_url": "https://steamcommunity.com/id/{u}",
        "type": "steam_html",
    },
]


async def _probe_single_platform(
    client: httpx.AsyncClient,
    platform: dict[str, Any],
    username: str,
) -> dict[str, Any]:
    """Probes a single platform endpoint for profile presence."""
    name = platform["name"]
    target_url = platform["url"].format(u=username)
    check_url = platform["check_url"].format(u=username)
    p_type = platform["type"]

    res_item = {
        "platform": name,
        "icon": platform["icon"],
        "category": platform["category"],
        "url": target_url,
        "status": "NOT_FOUND",
        "confidence": "none",
        "snippet": "",
    }

    try:
        resp = await client.get(check_url, timeout=5.0)

        if p_type == "api":  # GitHub
            if resp.status_code == 200:
                data = resp.json()
                if data.get("id"):
                    res_item["status"] = "FOUND"
                    res_item["confidence"] = "verified"
                    bio = data.get("bio") or ""
                    repos = data.get("public_repos", 0)
                    res_item["snippet"] = f"{repos} repos" + (f" | {bio[:60]}" if bio else "")

        elif p_type == "json_sub":  # Reddit
            if resp.status_code == 200:
                data = resp.json()
                if "data" in data and not data.get("error"):
                    res_item["status"] = "FOUND"
                    res_item["confidence"] = "verified"
                    karma = data.get("data", {}).get("total_karma", 0)
                    res_item["snippet"] = f"{karma} karma"

        elif p_type == "hn_api":  # HackerNews
            if resp.status_code == 200 and resp.text.strip() != "null":
                data = resp.json()
                if isinstance(data, dict) and data.get("id"):
                    res_item["status"] = "FOUND"
                    res_item["confidence"] = "verified"
                    res_item["snippet"] = f"Karma: {data.get('karma', 0)}"

        elif p_type == "gravatar_api":
            if resp.status_code == 200:
                data = resp.json()
                if data.get("entry"):
                    res_item["status"] = "FOUND"
                    res_item["confidence"] = "verified"
                    res_item["snippet"] = "Registered Gravatar profile"

        elif p_type == "telegram_html":
            if resp.status_code == 200:
                text = resp.text
                # If page contains tgme_page_title and not 'If you have Telegram, you can contact @... right away'
                if "tgme_page_title" in text and "extra_action" not in text:
                    res_item["status"] = "FOUND"
                    res_item["confidence"] = "probable"
                    res_item["snippet"] = "Active Telegram user/channel"

        elif p_type == "youtube_html":
            if resp.status_code == 200 and "channel" in resp.text.lower() and "404" not in resp.text:
                res_item["status"] = "FOUND"
                res_item["confidence"] = "probable"
                res_item["snippet"] = "YouTube Creator / Channel"

        elif p_type == "steam_html":
            if resp.status_code == 200 and "The specified profile could not be found" not in resp.text:
                res_item["status"] = "FOUND"
                res_item["confidence"] = "probable"
                res_item["snippet"] = "Steam Community ID"

        elif p_type == "tiktok_html":
            if resp.status_code == 200 and "Couldn't find this account" not in resp.text:
                res_item["status"] = "FOUND"
                res_item["confidence"] = "probable"
                res_item["snippet"] = "TikTok account detected"

        elif p_type == "status_code":
            if resp.status_code == 200:
                res_item["status"] = "FOUND"
                res_item["confidence"] = "probable"

    except Exception as exc:
        logger.debug(f"Platform probe notice for {name} ({username}): {exc}")

    return res_item


async def probe_multi_platform_profiles(username: str) -> dict[str, Any]:
    """
    Sweeps 10+ major platforms simultaneously for the specified username.
    Returns structured results, count of discovered accounts, and direct URLs.
    """
    clean_username = username.strip().lstrip("@")
    if not clean_username:
        return {"username": "", "total_probed": 0, "found_count": 0, "matches": []}

    async with httpx.AsyncClient(headers=_SAFE_HEADERS, follow_redirects=True) as client:
        tasks = [
            _probe_single_platform(client, p, clean_username)
            for p in PLATFORMS
        ]
        results = await asyncio.gather(*tasks, return_exceptions=False)

    found_matches = [r for r in results if r["status"] == "FOUND"]

    # Markdown brief
    lines = [f"### 🌐 Multi-Platform Profile Sweep: `@{clean_username}`\n"]
    lines.append(f"Swept **{len(PLATFORMS)}** public registries. Found **{len(found_matches)}** active profile(s):\n")

    if found_matches:
        for m in found_matches:
            snip = f" — *({m['snippet']})*" if m['snippet'] else ""
            lines.append(f"- {m['icon']} **[{m['platform']}]({m['url']})** {snip}")
    else:
        lines.append(f"- *No immediate matching handles discovered across the standard allowlist for `@{clean_username}`.*")

    return {
        "username": clean_username,
        "total_probed": len(PLATFORMS),
        "found_count": len(found_matches),
        "matches": results,
        "found_matches": found_matches,
        "markdown": "\n".join(lines),
    }

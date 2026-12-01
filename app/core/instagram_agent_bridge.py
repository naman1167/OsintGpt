"""
Instagram Agent Bridge for OsintGpt.

Provides seamless, in-turn cached integration between the autonomous chat agent
(Gemini Function Calling) and the Playwright Stealth Collector + AI Ingestion pipeline.
Ensures zero empty results whenever an active Instagram session is configured.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from app.config import settings
from app.core.ig_rate_guard import ig_rate_guard
from app.core.security import get_effective_instagram_session

logger = logging.getLogger(__name__)

# In-memory turn cache: { username: { "timestamp": float, "enriched": dict } }
_TARGET_CACHE: dict[str, dict[str, Any]] = {}
_CACHE_TTL_SECONDS = 900  # 15 minutes


async def get_or_collect_target_data(
    username: str,
    *,
    force_refresh: bool = False,
) -> dict[str, Any] | None:
    """
    Retrieves enriched Instagram intelligence for a target username.
    Uses cached Playwright collection if fresh; otherwise executes safe
    Chromium browser collection and AI ingestion pipeline.
    """
    clean_uname = username.strip().lstrip("@").lower()
    if not clean_uname:
        return None

    now = time.time()
    cached = _TARGET_CACHE.get(clean_uname)
    if not force_refresh and cached:
        if now - cached.get("timestamp", 0) < _CACHE_TTL_SECONDS:
            logger.info(f"[IGAgentBridge] Cache hit for @{clean_uname}")
            return cached.get("enriched")

    session_id = get_effective_instagram_session()
    if not session_id:
        logger.debug(f"[IGAgentBridge] No Instagram session configured; skipping Playwright bridge for @{clean_uname}")
        return None

    # Check rate guard status without double-acquiring (collect_instagram_via_playwright acquires it)
    health = ig_rate_guard.get_health_status()
    if not health.get("safe_to_scan"):
        logger.warning(
            f"[IGAgentBridge] Rate guard active ({health.get('status')}): {health.get('reason')}. Skipping Playwright scan."
        )
        return None

    try:
        from app.core.ig_playwright_collector import collect_instagram_via_playwright
        from app.core.instagram_collector_ingest import ingest_browser_collected_instagram_data

        logger.info(f"[IGAgentBridge] Launching Playwright stealth collector for @{clean_uname}...")
        raw_payload = await collect_instagram_via_playwright(
            clean_uname,
            session_id=session_id,
            max_following_pages=4,  # Fetch up to 200 following accounts
            max_followers_pages=2,
            max_comment_posts=6,
        )

        logger.info(f"[IGAgentBridge] Ingesting & enriching collected data for @{clean_uname}...")
        enriched = await ingest_browser_collected_instagram_data(raw_payload)

        _TARGET_CACHE[clean_uname] = {
            "timestamp": now,
            "raw": raw_payload,
            "enriched": enriched,
        }
        return enriched

    except Exception as exc:
        logger.warning(f"[IGAgentBridge] Error collecting @{clean_uname} via Playwright: {exc}")
        return None


def get_cached_target_data(username: str) -> dict[str, Any] | None:
    """Read-only access to cached target data without triggering a scan."""
    clean_uname = username.strip().lstrip("@").lower()
    cached = _TARGET_CACHE.get(clean_uname)
    if cached and time.time() - cached.get("timestamp", 0) < _CACHE_TTL_SECONDS:
        return cached.get("enriched")
    return None

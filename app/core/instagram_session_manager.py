"""
Instagram Session & Following Ingestion Manager for OsintGpt.

Handles:
1. One-click / In-chat session ID extraction and validation.
2. Permanent persistence of session credentials to .env.
3. Interactive pasted following handles extraction and classification.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


def extract_session_from_text(text: str) -> str | None:
    """Extracts an Instagram sessionid token from natural language or commands."""
    if not text:
        return None
    raw = text.strip()

    # Pattern 1: explicit commands like "set session <id>", "session: <id>", "sessionid = <id>"
    m1 = re.search(
        r"(?:set\s+session|sessionid[:=]?\s*|session[:=]?\s*|ig_session[:=]?\s*)([a-zA-Z0-9_\-\.%]{20,})",
        raw,
        re.I,
    )
    if m1:
        return m1.group(1).strip()

    # Pattern 2: Raw Instagram URL-encoded session cookie: e.g. 123456789%3AabcXYZ_123%3A12
    m2 = re.search(r"\b([0-9]{8,}%3A[a-zA-Z0-9_\-]+%3A[0-9]+)\b", raw)
    if m2:
        return m2.group(1).strip()

    # Pattern 3: Colon-separated raw session: e.g. 123456789:abcXYZ_123:12
    m3 = re.search(r"\b([0-9]{8,}:[a-zA-Z0-9_\-]+:[0-9]+)\b", raw)
    if m3:
        return m3.group(1).strip()

    # Pattern 4: Standalone 30+ char hex/alphanumeric string with %3A
    if len(raw) >= 30 and "%3a" in raw.lower() and not raw.startswith("http"):
        return raw

    return None


async def validate_instagram_session(session_id: str) -> dict[str, Any]:
    """
    Validates the session cookie against Instagram API.
    Returns status dict with active status and optional username.
    """
    clean_id = session_id.strip()
    ds_user_id = clean_id.split("%3A")[0].split(":")[0] if ("%3A" in clean_id or ":" in clean_id) else ""
    cookie_str = f"sessionid={clean_id};"
    if ds_user_id:
        cookie_str += f" ds_user_id={ds_user_id};"
    test_url = "https://www.instagram.com/api/v1/users/web_profile_info/?username=instagram"
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "X-IG-App-ID": "936619743392459",
        "Accept": "*/*",
        "Cookie": cookie_str,
        "Referer": "https://www.instagram.com/instagram/",
    }
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers) as client:
            resp = await client.get(test_url)
            if resp.status_code == 200:
                return {"valid": True, "status": "authenticated", "message": "Session is active and authenticated"}
            elif resp.status_code == 401 or resp.status_code == 403:
                return {"valid": False, "status": "expired", "message": "Instagram rejected session (401/403 Unauthorized)"}
            else:
                # Instagram sometimes returns 404/302 for security checks while the friendship API still functions
                return {"valid": True, "status": "unverified_active", "message": f"Cookie accepted (status {resp.status_code})"}
    except Exception as exc:
        logger.debug(f"Instagram session validation network notice: {exc}")
        # Default to trusting the user's provided token if offline/transient error
        return {"valid": True, "status": "transient_offline", "message": f"Saved without live validation: {exc}"}


def save_instagram_session_to_env(
    session_id: str,
    env_path: str = ".env",
    *,
    workspace_id: str | None = None,
) -> bool:
    """
    Persist Instagram session credentials cleanly.
    - In production: binds strictly to the caller's isolated workspace in memory (never mutates .env or other users).
    - In development: persists to local .env and runtime settings for convenience.
    """
    from app.core.security import set_workspace_ig_session

    clean_id = session_id.strip()
    set_workspace_ig_session(workspace_id, clean_id)

    if getattr(settings, "APP_ENV", "development").lower() == "production":
        logger.info("Bound Instagram session (%s...) to isolated workspace scope.", clean_id[:8])
        return True

    try:
        # 1. Update runtime configuration & environment variables (dev single-tenant mode)
        setattr(settings, "INSTAGRAM_SESSION_ID", clean_id)
        setattr(settings, "OSINTGRAM_SESSION_ID", clean_id)
        os.environ["INSTAGRAM_SESSION_ID"] = clean_id
        os.environ["OSINTGRAM_SESSION_ID"] = clean_id

        # 2. Update .env file
        lines: list[str] = []
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

        has_ig = False
        has_os = False
        new_lines: list[str] = []
        for line in lines:
            if line.startswith("INSTAGRAM_SESSION_ID="):
                new_lines.append(f"INSTAGRAM_SESSION_ID={clean_id}\n")
                has_ig = True
            elif line.startswith("OSINTGRAM_SESSION_ID="):
                new_lines.append(f"OSINTGRAM_SESSION_ID={clean_id}\n")
                has_os = True
            else:
                new_lines.append(line)

        if not has_ig:
            new_lines.append(f"INSTAGRAM_SESSION_ID={clean_id}\n")
        if not has_os:
            new_lines.append(f"OSINTGRAM_SESSION_ID={clean_id}\n")

        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)

        logger.info(f"Successfully saved Instagram session ({clean_id[:8]}...) to {env_path}")
        return True
    except Exception as exc:
        logger.error(f"Failed to persist session to {env_path}: {exc}")
        return False


def extract_pasted_following_handles(text: str) -> list[str]:
    """
    Extracts a list of Instagram handles from a pasted message.
    E.g. 'following: @user1, @user2, user3' or 'he follows @virat.kohli, @nike...'
    """
    if not text:
        return []

    is_following_context = any(
        kw in text.lower()
        for kw in ("following:", "follows:", "followings:", "following list", "following accounts", "yeh follow karta hai", "inko follow karta")
    )
    # Also trigger if 3 or more @ handles are in the text
    handles = re.findall(r"@([a-zA-Z0-9_\.]{2,30})", text)
    if is_following_context:
        # Also grab comma-separated words after 'following:'
        sub_text = re.split(r"(?:following:|follows:|followings:)", text, flags=re.I)[-1]
        tokens = [t.strip().lstrip("@").strip(",;\"'") for t in re.split(r"[\s,;\n]+", sub_text) if t.strip()]
        for t in tokens:
            if re.match(r"^[a-zA-Z0-9_\.]{2,30}$", t) and t.lower() not in [h.lower() for h in handles]:
                # Exclude common english stopwords
                if t.lower() not in {"and", "or", "the", "with", "is", "he", "she", "follows", "following", "accounts", "hai"}:
                    handles.append(t)

    return list(dict.fromkeys(handles))  # Preserve order, deduplicate

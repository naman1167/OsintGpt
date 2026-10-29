"""
OpenTrace Local — Anti-Bot & CAPTCHA Challenge Detector.

Inspects HTTP status codes, response headers, and response body HTML markers
to identify anti-bot / CAPTCHA challenges during scans.

Strict Policy:
- Never retries automatically upon detection.
- Never rotates proxies or headers to evade detection.
- Transitions tool/provider state to 'awaiting_human_verification'.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# Primary challenge keywords & markers in response body HTML
BODY_CHALLENGE_MARKERS: list[str] = [
    "captcha",
    "recaptcha",
    "hcaptcha",
    "cf-turnstile",
    "cf-challenge",
    "Just a moment...",
    "Checking your browser",
    "Please verify you are human",
    "google.com/recaptcha",
    "hcaptcha.com",
    "challenges.cloudflare.com",
    "g-recaptcha",
    "h-captcha",
]

# Specific challenge status codes requiring inspection
CHALLENGE_STATUS_CODES: set[int] = {403, 429, 503}


def detect_challenge(
    status_code: int,
    headers: dict[str, str] | Any,
    body: str,
    provider_name: str = "",
) -> dict[str, Any]:
    """
    Inspects response HTTP status code, headers, and body for challenge markers.

    Returns a structured dictionary indicating whether a challenge was detected,
    its classification type, and status transition label.
    """
    # Normalize headers dictionary keys to lowercase
    header_map: dict[str, str] = {}
    if isinstance(headers, dict):
        header_map = {str(k).lower(): str(v).lower() for k, v in headers.items()}
    elif hasattr(headers, "items"):
        header_map = {str(k).lower(): str(v).lower() for k, v in headers.items()}

    detected_markers: list[str] = []
    body_lower = body.lower() if body else ""

    # 1. Check body markers
    for marker in BODY_CHALLENGE_MARKERS:
        if marker.lower() in body_lower:
            detected_markers.append(marker)

    # 2. Check header markers
    cf_mitigated = "cf-mitigated" in header_map
    server_is_cf = "cloudflare" in header_map.get("server", "")

    header_challenge_detected = cf_mitigated or (server_is_cf and bool(detected_markers))

    # 3. Decision logic
    is_challenge = False
    if status_code in CHALLENGE_STATUS_CODES:
        if detected_markers or header_challenge_detected or cf_mitigated:
            is_challenge = True
    elif status_code == 200:
        # Check for inline challenge pages served with status 200 (e.g. Turnstile or Cloudflare interstitial)
        if any(
            m.lower() in body_lower
            for m in ["cf-turnstile", "g-recaptcha", "h-captcha", "challenges.cloudflare.com"]
        ):
            is_challenge = True

    if not is_challenge:
        return {
            "is_challenge": False,
            "challenge_type": None,
            "provider": provider_name,
            "status": None,
            "detected_markers": [],
        }

    # Classify challenge type
    challenge_type = "browser_relay"
    if "g-recaptcha" in body_lower or "recaptcha" in body_lower or "google.com/recaptcha" in body_lower:
        challenge_type = "browser_relay"
    elif "h-captcha" in body_lower or "hcaptcha" in body_lower or "hcaptcha.com" in body_lower:
        challenge_type = "browser_relay"
    elif "cf-turnstile" in body_lower or "challenges.cloudflare.com" in body_lower:
        challenge_type = "browser_relay"
    elif "data:image/" in body_lower or "captcha_image" in body_lower:
        challenge_type = "static_image"

    logger.warning(
        "Anti-bot/CAPTCHA challenge detected for provider '%s' [Status: %d, Type: %s, Markers: %s]",
        provider_name,
        status_code,
        challenge_type,
        detected_markers,
    )

    return {
        "is_challenge": True,
        "challenge_type": challenge_type,
        "provider": provider_name,
        "status": "awaiting_human_verification",
        "detected_markers": detected_markers,
    }

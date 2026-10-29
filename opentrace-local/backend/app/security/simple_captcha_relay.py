"""
OpenTrace Local — Simple Static Image CAPTCHA Relay.

For older, static image/text CAPTCHAs (not reCAPTCHA/hCaptcha/Turnstile) where a
simple image challenge is served directly.

Extracts the challenge image and relays it to the frontend UI so the authorized
human operator can enter the answer manually.

STRICT RULE:
- Never attempts OCR, ML solving, token injection, or auto-filling.
- Answer is entered only by the human operator.
"""

from __future__ import annotations

import datetime
import logging
import uuid
from typing import Any

from app.db import get_db

logger = logging.getLogger(__name__)


async def capture_and_relay_challenge(
    investigation_id: str,
    provider_name: str,
    captcha_image_b64: str,
    target_url: str = "",
    timeout_seconds: int = 120,
) -> str:
    """
    For static image-based CAPTCHAs only. Extracts the challenge image
    and relays it to the frontend for manual solving.
    """
    db = await get_db()
    challenge_id = str(uuid.uuid4())[:8]

    now = datetime.datetime.now(datetime.UTC)
    expires_at = now + datetime.timedelta(seconds=timeout_seconds)

    challenge_record: dict[str, Any] = {
        "_id": challenge_id,
        "id": challenge_id,
        "investigation_id": investigation_id,
        "provider": provider_name,
        "challenge_type": "static_image",
        "challenge_image_base64": captcha_image_b64,
        "target_url": target_url,
        "status": "awaiting_human_verification",
        "created_at": now.isoformat(),
        "expires_at": expires_at.isoformat(),
    }

    await db.challenges.insert_one(challenge_record)
    logger.info(
        "Static image CAPTCHA challenge created [ID: %s, Investigation: %s, Provider: %s]",
        challenge_id,
        investigation_id,
        provider_name,
    )
    return challenge_id

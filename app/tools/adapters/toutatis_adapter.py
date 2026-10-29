"""
Toutatis Instagram Identity Lookup Adapter.

Uses Instagram's public password-recovery endpoint (same as Toutatis tool) to
extract the obfuscated phone number and email address linked to any public
Instagram handle — WITHOUT needing a password or full login session.

This is one of the highest-value OSINT data points because:
- It can confirm whether a phone number belongs to a known Instagram account.
- The obfuscated phone (+91 99****4212) can be matched against a target phone
  to provide a CONFIRMED identity link between a phone and social profile.

SAFETY & POLICY COMPLIANCE:
- Only queries the public `/api/v1/users/lookup/` endpoint (same as pressing
  "Forgot Password?" on Instagram — zero privileged access).
- Returns ONLY obfuscated data (masked phone, masked email). Never full credentials.
- No session token required — uses the same anonymous lookup that Instagram
  exposes for account recovery.
- Requires user_confirmed=True.
- A match is an investigative lead, NOT legal proof of identity.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from typing import Any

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

logger = logging.getLogger(__name__)

_DISCLAIMER = (
    "Obfuscated identity data sourced from Instagram's public password-recovery endpoint. "
    "This reflects the account's registered credentials in masked form only — no passwords, "
    "no full phone numbers, and no private messages are accessed. Results are investigative "
    "leads and NOT legal proof of identity."
)

_PRIVACY_NOTES = (
    "Queries Instagram's public password-recovery API (/api/v1/users/lookup/) using the same "
    "request that occurs when a user clicks 'Forgot Password?' on Instagram. "
    "No credentials are transmitted. Response contains only masked (obfuscated) contact data."
)


def _run_toutatis_advanced_lookup(username: str) -> dict[str, Any]:
    """Synchronous wrapper for toutatis.advanced_lookup."""
    try:
        from toutatis import advanced_lookup  # type: ignore[import]
        result = advanced_lookup(username)
        return result
    except Exception as exc:
        return {"user": None, "error": str(exc)}


class ToutatisAdapter(OSINTToolProvider):
    """
    Adapter executing Toutatis's advanced Instagram identity lookup.

    Extracts obfuscated phone number and email linked to a public Instagram handle
    by querying Instagram's anonymous password-recovery endpoint.
    """

    metadata = OSINTToolMetadata(
        name="toutatis",
        display_name="Toutatis Instagram Identity Probe",
        description=(
            "Extracts masked phone number and email linked to an Instagram account "
            "via the public password-recovery endpoint (no login required). "
            "High-value identity chain: if the masked phone matches investigation phone → CONFIRMED link."
        ),
        supported_inputs=["username"],
        risk_level="medium",
        required_api_keys=[],
        rate_limit_per_minute=10,
        default_cache_ttl=86400,
        terms_url="https://github.com/megadose/toutatis",
        privacy_notes=_PRIVACY_NOTES,
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        try:
            from toutatis import advanced_lookup  # noqa: F401
            return True
        except ImportError:
            return False

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        username = tool_input.value.strip().lstrip("@")
        if not username or len(username) < 2:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type="username",
                input_value=tool_input.value,
                error_message="Invalid Instagram username provided.",
                disclaimer=_DISCLAIMER,
            )

        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="blocked",
                input_type="username",
                input_value=username,
                error_message="Blocked: user confirmation required before querying Instagram identity endpoints.",
                disclaimer=_DISCLAIMER,
            )

        # Cache check
        cache_key = f"toutatis:{hashlib.sha256(username.lower().encode()).hexdigest()[:16]}"
        cached = get_osint_cached_response(cache_key, self.metadata.default_cache_ttl)
        if cached and "evidence_items" in cached:
            logger.info("[toutatis] Cache HIT for username=%s", username)
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="success",
                input_type="username",
                input_value=username,
                cached=True,
                evidence_items=[OSINTEvidenceData(**item) for item in cached["evidence_items"]],
                disclaimer=_DISCLAIMER,
            )

        log_osint_usage(self.metadata.name)

        # Run in thread pool to avoid blocking the event loop
        loop = asyncio.get_event_loop()
        try:
            raw = await asyncio.wait_for(
                loop.run_in_executor(None, _run_toutatis_advanced_lookup, username),
                timeout=20.0,
            )
        except asyncio.TimeoutError:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="timeout",
                input_type="username",
                input_value=username,
                error_message=f"Toutatis lookup timed out for @{username}.",
                disclaimer=_DISCLAIMER,
            )
        except Exception as exc:
            logger.warning("[toutatis] Unexpected error for %s: %s", username, exc)
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="username",
                input_value=username,
                error_message=f"Toutatis lookup failed: {exc}",
                disclaimer=_DISCLAIMER,
            )

        # Handle error from toutatis
        if raw.get("error"):
            err_msg = raw["error"]
            err_lower = str(err_msg).lower()
            if "rate limit" in err_lower or "429" in err_lower:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="rate_limited",
                    input_type="username",
                    input_value=username,
                    error_message=f"Instagram rate-limited the lookup for @{username}. Try again later.",
                    disclaimer=_DISCLAIMER,
                )
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="partial",
                input_type="username",
                input_value=username,
                error_message=f"Toutatis could not resolve @{username}: {err_msg}",
                disclaimer=_DISCLAIMER,
            )

        user_data: dict[str, Any] = raw.get("user", {}) or {}
        evidence_items: list[OSINTEvidenceData] = []

        profile_url = f"https://www.instagram.com/{username}/"

        # Extract masked phone
        obfuscated_phone = (
            user_data.get("obfuscated_phone")
            or user_data.get("phone_number")
        )
        if obfuscated_phone:
            evidence_items.append(
                OSINTEvidenceData(
                    source_url=profile_url,
                    source_domain="instagram.com",
                    source_type="social_identity",
                    title=f"Instagram Linked Phone (Masked) — @{username}",
                    snippet_or_excerpt=(
                        f"Masked phone registered to @{username}: {obfuscated_phone}. "
                        "If visible digits match your target phone, this is a HIGH-CONFIDENCE "
                        "identity link between the phone number and this Instagram account."
                    ),
                    raw_data={"masked_phone": obfuscated_phone, "username": username},
                    normalized_fields={"masked_phone": obfuscated_phone, "platform": "instagram"},
                    confidence="high",
                    limitations=[
                        "Phone number is masked — full number not disclosed by Instagram.",
                        "Match to target phone is probabilistic based on visible digit overlap.",
                    ],
                )
            )

        # Extract masked email
        obfuscated_email = (
            user_data.get("obfuscated_email")
            or user_data.get("email")
        )
        if obfuscated_email:
            evidence_items.append(
                OSINTEvidenceData(
                    source_url=profile_url,
                    source_domain="instagram.com",
                    source_type="social_identity",
                    title=f"Instagram Linked Email (Masked) — @{username}",
                    snippet_or_excerpt=(
                        f"Masked email registered to @{username}: {obfuscated_email}. "
                        "Visible characters narrow down the email domain and name prefix — "
                        "cross-reference with breach databases or email permutations."
                    ),
                    raw_data={"masked_email": obfuscated_email, "username": username},
                    normalized_fields={"masked_email": obfuscated_email, "platform": "instagram"},
                    confidence="high",
                    limitations=[
                        "Email is masked — only partial characters are visible.",
                        "Use for cross-referencing, not as definitive identification.",
                    ],
                )
            )

        # Extract user ID if available
        user_id = user_data.get("userID") or user_data.get("pk")
        if user_id:
            evidence_items.append(
                OSINTEvidenceData(
                    source_url=profile_url,
                    source_domain="instagram.com",
                    source_type="social_identity",
                    title=f"Instagram User ID — @{username}",
                    snippet_or_excerpt=(
                        f"Instagram internal user ID for @{username}: {user_id}. "
                        "This numeric ID is stable even if the username changes."
                    ),
                    raw_data={"user_id": str(user_id), "username": username},
                    normalized_fields={"user_id": str(user_id), "platform": "instagram"},
                    confidence="high",
                    limitations=["User ID alone does not reveal personal identity."],
                )
            )

        if not evidence_items:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="partial",
                input_type="username",
                input_value=username,
                evidence_items=[],
                error_message=f"Instagram account @{username} exists but contact data (phone/email) is protected.",
                disclaimer=_DISCLAIMER,
            )

        # Cache and return
        set_osint_cached_response(
            cache_key,
            self.metadata.name,
            {"evidence_items": [item.model_dump() for item in evidence_items]},
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status="success",
            input_type="username",
            input_value=username,
            evidence_items=evidence_items,
            disclaimer=_DISCLAIMER,
        )

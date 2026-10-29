"""
HaveIBeenPwned (HIBP) Breach Notification Adapter.

Retrieves public breach exposure metadata via the official HaveIBeenPwned v3 API.

SAFETY & POLICY BOUNDARIES:
- Minimal exposure metadata ONLY (breach names, dates, count).
- NO passwords, password hashes, auth tokens, secrets, or dump records.
- Disabled by default (ENABLE_HIBP=false).
- Requires HIBP_API_KEY in environment. Never logs or exposes the key.
- Requires user_confirmed=True AND valid authorization_scope.
- Sensitive input validator rejects credential dumps (email:password) or secrets.
- SHA-256 email hashing for cache keys.
- Does NOT claim identity, account compromise, or wrongdoing.

Wording Policy:
"This result indicates that the queried email may have appeared in a provider-indexed breach notification. It does not prove current account compromise, ownership, identity, or wrongdoing."
"""

import hashlib
from typing import Any

import httpx

from app.config import settings
from app.core.sensitive_data_policy import validate_sensitive_input
from app.core.sensitive_lookup_policy import validate_lookup_authorization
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

_MANDATORY_DISCLAIMER = (
    "This result indicates that the queried email may have appeared in a provider-indexed "
    "breach notification. It does not prove current account compromise, ownership, identity, or wrongdoing."
)


def _email_hash(email: str) -> str:
    norm = email.strip().lower()
    return hashlib.sha256(norm.encode()).hexdigest()


class HIBPNotificationAdapter(OSINTToolProvider):
    """
    Public breach exposure notification adapter using HaveIBeenPwned API v3.
    """

    metadata = OSINTToolMetadata(
        name="hibp_notification",
        display_name="HaveIBeenPwned Breach Notification",
        description=(
            "Queries public breach notification index for minimal exposure metadata. "
            "Returns breach names and dates only. Zero passwords, hashes, or credentials."
        ),
        supported_inputs=["email"],
        risk_level="medium",
        required_api_keys=["HIBP_API_KEY"],
        rate_limit_per_minute=40,
        default_cache_ttl=86400,
        terms_url="https://haveibeenpwned.com/API/v3",
        privacy_notes=(
            "Queries HaveIBeenPwned API v3 with hibernation/cache control. "
            "Transmits queried email with custom User-Agent. Requires explicit authorization scope."
        ),
        limitations_disclaimer=_MANDATORY_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        return bool(
            getattr(settings, "ENABLE_HIBP", False) and getattr(settings, "HIBP_API_KEY", None)
        )

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        # 1. Sensitive input validation (reject credential dumps, passwords, API keys)
        sens_val = validate_sensitive_input(raw_val)
        if sens_val.is_sensitive:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="sensitive_data_rejected",
                input_type=tool_input.input_type,
                input_value="[REDACTED_SENSITIVE_INPUT]",
                error_message=sens_val.reason or "Sensitive material rejected.",
                disclaimer=_MANDATORY_DISCLAIMER,
            )

        email = raw_val.lower()

        # 2. Enabled guard
        if not getattr(settings, "ENABLE_HIBP", False):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="disabled",
                input_type=tool_input.input_type,
                input_value=email,
                error_message="HIBP breach notification is disabled. Set ENABLE_HIBP=true in settings.",
                disclaimer=_MANDATORY_DISCLAIMER,
            )

        # 3. API key check
        api_key = getattr(settings, "HIBP_API_KEY", None)
        if not api_key:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_configured",
                input_type=tool_input.input_type,
                input_value=email,
                error_message="HIBP_API_KEY is not configured in environment.",
                disclaimer=_MANDATORY_DISCLAIMER,
            )

        # 4. Confirmation gate
        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="confirmation_required",
                input_type=tool_input.input_type,
                input_value=email,
                error_message="HIBP breach notification lookup requires user confirmation.",
                disclaimer=_MANDATORY_DISCLAIMER,
            )

        # 5. Authorization policy check
        scope = getattr(tool_input, "authorization_scope", None) or "authorized_incident_response"
        auth_val = validate_lookup_authorization(scope, email)
        if not auth_val.is_valid:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="authorization_required",
                input_type=tool_input.input_type,
                input_value=email,
                error_message=auth_val.error_message or "Case authorization scope required.",
                disclaimer=_MANDATORY_DISCLAIMER,
            )

        # 6. Cache check by SHA-256 email hash
        e_hash = _email_hash(email)
        cache_key = f"hibp:{e_hash}"
        ttl = getattr(settings, "OSINT_CACHE_TTL_SECONDS", self.metadata.default_cache_ttl)
        cached = get_osint_cached_response(cache_key, ttl)

        raw_breaches: list[dict[str, Any]]
        was_cached = cached is not None

        if not was_cached:
            base_url = getattr(settings, "HIBP_API_URL", "https://haveibeenpwned.com/api/v3")
            user_agent = getattr(
                settings, "NOMINATIM_USER_AGENT", "FraudTrace/1.0 (osint-research)"
            )

            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(
                        f"{base_url}/breachedaccount/{email}",
                        params={"truncateResponse": "true"},
                        headers={"hibp-api-key": api_key, "User-Agent": user_agent},
                    )
            except httpx.TimeoutException:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="timeout",
                    input_type=tool_input.input_type,
                    input_value=email,
                    error_message="HIBP request timed out.",
                    disclaimer=_MANDATORY_DISCLAIMER,
                )
            except httpx.RequestError as e:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="error",
                    input_type=tool_input.input_type,
                    input_value=email,
                    error_message=f"Network error: {e!s}",
                    disclaimer=_MANDATORY_DISCLAIMER,
                )

            if resp.status_code == 404:
                raw_breaches = []
            elif resp.status_code == 429:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="rate_limited",
                    input_type=tool_input.input_type,
                    input_value=email,
                    error_message="Rate limited by HIBP API.",
                    disclaimer=_MANDATORY_DISCLAIMER,
                )
            elif resp.status_code != 200:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="error",
                    input_type=tool_input.input_type,
                    input_value=email,
                    error_message=f"HIBP API returned HTTP {resp.status_code}.",
                    disclaimer=_MANDATORY_DISCLAIMER,
                )
            else:
                parsed_resp = resp.json()
                raw_breaches = parsed_resp if isinstance(parsed_resp, list) else []

            set_osint_cached_response(
                cache_key, self.metadata.name, {"breaches": raw_breaches, "email_hash": e_hash}
            )
            log_osint_usage(self.metadata.name)
        else:
            raw_breaches = cached.get("breaches", [])  # type: ignore[union-attr]

        # Extract minimal public metadata ONLY
        breach_names = [str(b.get("Name", "Unknown")) for b in raw_breaches if isinstance(b, dict)]
        breach_count = len(breach_names)

        snippet = (
            f"Breach Count: {breach_count} | "
            f"Public Index Names: {', '.join(breach_names[:5]) if breach_names else 'None'} | "
            f"Hash: {e_hash[:12]}… | "
            f"Note: {_MANDATORY_DISCLAIMER}"
        )

        ev = OSINTEvidenceData(
            source_url="https://haveibeenpwned.com/",
            source_domain="haveibeenpwned.com",
            source_type="breach_notification",
            title=f"HIBP Exposure Notification ({breach_count} breach index records)",
            snippet_or_excerpt=snippet,
            raw_data={
                "email_hash": e_hash,
                "breach_count": breach_count,
                "breach_names": breach_names,
                "authorization_scope": scope,
            },
            normalized_fields={
                "email_hash": e_hash,
                "breach_count": breach_count,
                "breach_names": breach_names,
                "authorization_scope": scope,
                "disclaimer": _MANDATORY_DISCLAIMER,
            },
            confidence="low",  # Exposure indicator only
            limitations=[_MANDATORY_DISCLAIMER],
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="success",
            input_type=tool_input.input_type,
            input_value=email,
            evidence_items=[ev],
            cached=was_cached,
            disclaimer=_MANDATORY_DISCLAIMER,
        )

import asyncio
import re
from typing import Any

import httpx

from app.config import settings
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


class HunterAdapter(OSINTToolProvider):
    """
    Adapter for Hunter.io Email Verifier API (v2).
    Verifies deliverability, MX records, SMTP checks, and disposable/webmail domain indicators.
    """

    metadata = OSINTToolMetadata(
        name="hunter_email_verifier",
        display_name="Hunter.io Email Verifier",
        description="Public domain and SMTP deliverability verification for email addresses.",
        supported_inputs=["email"],
        risk_level="medium",
        required_api_keys=["HUNTER_API_KEY"],
        rate_limit_per_minute=30,
        default_cache_ttl=86400,
        terms_url="https://hunter.io/terms-of-service",
        privacy_notes="Sends only the candidate email address to Hunter.io API. Requires user confirmation.",
        limitations_disclaimer="Corporate/public-source enrichment; not identity proof. Email verification verifies SMTP deliverability and domain mail records only.",
    )

    async def health_check(self) -> bool:
        """
        Validates if the Hunter adapter is enabled and configured with an API key.
        """
        if not (settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_HUNTER):
            return False
        return bool(settings.HUNTER_API_KEY)

    def validate_email(self, email_str: str) -> tuple[bool, str]:
        """
        Validates that the input is a valid email address structure.
        """
        val = email_str.strip().lower()
        if not val:
            return False, "Email address cannot be empty."

        # RFC 5322 basic pattern
        pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if not re.match(pattern, val):
            return False, f"'{val}' is not a syntactically valid email address."

        if len(val) > 254:
            return False, "Email address length exceeds 254 characters."

        return True, ""

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        """
        Safely executes email verification against Hunter.io API.
        """
        raw_email = tool_input.value.strip().lower()

        # 1. Enabled check
        if not (settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_HUNTER):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_configured",
                input_type="email",
                input_value=raw_email,
                error_message="Hunter adapter is disabled. Enable with ENABLE_OPTIONAL_TOOLS=true or ENABLE_HUNTER=true.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 2. Key configuration check
        api_key = settings.HUNTER_API_KEY
        if not api_key:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_configured",
                input_type="email",
                input_value=raw_email,
                error_message="Hunter.io API key is missing. Set HUNTER_API_KEY in environment variables.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 3. Confirmation check for medium-risk tool
        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_checked",
                input_type="email",
                input_value=raw_email,
                error_message="Medium-risk external enrichment requires explicit user confirmation before query execution.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 4. Input validation
        is_valid, err = self.validate_email(raw_email)
        if not is_valid:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="email",
                input_value=raw_email,
                error_message=f"Email Validation Error: {err}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 5. Check cache
        cache_key = f"hunter:{raw_email}"
        cached = get_osint_cached_response(cache_key, settings.OSINT_CACHE_TTL_SECONDS)
        if cached is not None:
            return self._parse_response(raw_email, cached, cached=True)

        # 6. Build API URL and Params (Passing API key in params per official Hunter spec)
        base_url = (settings.HUNTER_BASE_URL or "https://api.hunter.io/v2").rstrip("/")
        url = f"{base_url}/email-verifier"
        params: dict[str, str] = {"email": raw_email, "api_key": api_key}

        # 7. Call API with 10s timeout and bounded retry
        retries = 2
        attempt = 0
        response_data: dict[str, Any] = {}
        last_exception: Exception | None = None
        status_code = 200

        while attempt <= retries:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(url, params=params)
                    status_code = resp.status_code

                    if resp.status_code == 200:
                        try:
                            response_data = resp.json()
                        except Exception:
                            return OSINTToolOutput(
                                provider_name=self.metadata.name,
                                status="error",
                                input_type="email",
                                input_value=raw_email,
                                error_message="Received malformed JSON response from Hunter API.",
                                disclaimer=self.metadata.limitations_disclaimer,
                            )
                        break
                    elif resp.status_code == 429:
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="quota_exceeded",
                            input_type="email",
                            input_value=raw_email,
                            error_message="Hunter.io monthly/daily request quota exceeded (HTTP 429).",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
                    elif resp.status_code in (401, 403):
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="blocked",
                            input_type="email",
                            input_value=raw_email,
                            error_message="Hunter.io API authentication failed: Invalid or unauthorized API key.",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
                    elif resp.status_code == 422:
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="error",
                            input_type="email",
                            input_value=raw_email,
                            error_message="Hunter.io reported unprocessable email address (HTTP 422).",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
                    elif resp.status_code >= 500:
                        attempt += 1
                        if attempt <= retries:
                            await asyncio.sleep(2**attempt)
                        continue
                    else:
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="error",
                            input_type="email",
                            input_value=raw_email,
                            error_message=f"Hunter API returned HTTP {resp.status_code}.",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
            except httpx.TimeoutException as e:
                last_exception = e
                attempt += 1
                if attempt <= retries:
                    await asyncio.sleep(2**attempt)
            except Exception as e:
                last_exception = e
                attempt += 1
                if attempt <= retries:
                    await asyncio.sleep(2**attempt)

        if not response_data:
            err_msg = f"Hunter.io verification failed after {retries + 1} attempts."
            if isinstance(last_exception, httpx.TimeoutException):
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="timeout",
                    input_type="email",
                    input_value=raw_email,
                    error_message=f"{err_msg} Last error: Timeout connecting to Hunter.io.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="email",
                input_value=raw_email,
                error_message=f"{err_msg} HTTP status: {status_code}. Last error: {last_exception!s}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 8. Cache response & record usage
        # Redact raw data before saving to cache
        redacted_data = self._redact_secrets(response_data)
        set_osint_cached_response(cache_key, self.metadata.name, redacted_data)
        log_osint_usage(self.metadata.name)

        return self._parse_response(raw_email, redacted_data, cached=False)

    def _redact_secrets(self, data: dict[str, Any]) -> dict[str, Any]:
        """
        Removes any sensitive or internal keys from raw response before persistence.
        """
        cleaned = dict(data)
        if "meta" in cleaned and isinstance(cleaned["meta"], dict):
            meta = dict(cleaned["meta"])
            meta.pop("api_key", None)
            cleaned["meta"] = meta
        return cleaned

    def _parse_response(
        self, email: str, response_json: dict[str, Any], cached: bool
    ) -> OSINTToolOutput:
        """
        Extracts minimum required deliverability and domain metadata fields.
        """
        data = response_json.get("data", {}) if isinstance(response_json.get("data"), dict) else {}

        status_result = data.get("result", "unknown")  # deliverable, undeliverable, risky, unknown
        score = data.get("score", 0)
        regexp = data.get("regexp", False)
        gibberish = data.get("gibberish", False)
        disposable = data.get("disposable", False)
        webmail = data.get("webmail", False)
        mx_records = data.get("mx_records", False)
        smtp_check = data.get("smtp_check", False)
        smtp_server = data.get("smtp_server", "")

        domain = email.split("@")[1] if "@" in email else "unknown"

        snippet = (
            f"Deliverability: {status_result.upper()} (Score: {score}/100) | "
            f"MX Records: {mx_records}, SMTP Valid: {smtp_check} | "
            f"Disposable: {disposable}, Webmail: {webmail}, Server: {smtp_server or 'None'}"
        )

        normalized_fields = {
            "email": email,
            "domain": domain,
            "deliverability": status_result,
            "confidence_score": score,
            "is_regexp_valid": regexp,
            "is_gibberish": gibberish,
            "is_disposable": disposable,
            "is_webmail": webmail,
            "has_mx_records": mx_records,
            "smtp_valid": smtp_check,
            "smtp_server": smtp_server,
        }

        limitations = [
            self.metadata.limitations_disclaimer,
            "Deliverability verification does not confirm identity or account control by any individual.",
        ]

        evidence_item = OSINTEvidenceData(
            source_url="https://api.hunter.io/v2/email-verifier",
            source_domain="hunter.io",
            source_type="email_verification",
            title=f"Email Deliverability: {email} ({status_result})",
            snippet_or_excerpt=snippet,
            raw_data=data,
            normalized_fields=normalized_fields,
            confidence="low",
            limitations=limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="success",
            input_type="email",
            input_value=email,
            evidence_items=[evidence_item],
            cached=cached,
            disclaimer=self.metadata.limitations_disclaimer,
        )

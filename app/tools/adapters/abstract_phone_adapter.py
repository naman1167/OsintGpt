import asyncio
import urllib.parse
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
    PhoneLookupResult,
)


class AbstractPhoneAdapter(OSINTToolProvider):
    """
    Adapter for Abstract Phone Validation API (v1).
    Provides optional cloud carrier, line type, country, and format verification.
    """

    metadata = OSINTToolMetadata(
        name="abstract_phone",
        display_name="Abstract Phone Validation API",
        description="Optional cloud carrier and line type validation API.",
        supported_inputs=["phone"],
        risk_level="medium",
        required_api_keys=["ABSTRACT_PHONE_API_KEY"],
        rate_limit_per_minute=30,
        default_cache_ttl=86400,
        terms_url="https://www.abstractapi.com/legal/terms-of-service",
        privacy_notes="Transmits target phone number to Abstract API. Requires user confirmation.",
        limitations_disclaimer="Commercial phone validation reflects telecom carrier database allocations only. Strictly does not prove subscriber name or physical location.",
    )

    async def health_check(self) -> bool:
        """
        Validates if the adapter is enabled and configured with an API key.
        """
        if not (settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_ABSTRACT_PHONE):
            return False
        return bool(settings.ABSTRACT_PHONE_API_KEY)

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_phone = tool_input.value.strip()

        # 1. Enabled check
        if not (settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_ABSTRACT_PHONE):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="disabled",
                input_type="phone",
                input_value=raw_phone,
                error_message="Abstract Phone adapter is disabled. Enable with ENABLE_ABSTRACT_PHONE=true.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 2. Key configuration check
        api_key = settings.ABSTRACT_PHONE_API_KEY
        if not api_key:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_configured",
                input_type="phone",
                input_value=raw_phone,
                error_message="Abstract Phone API key is missing. Set ABSTRACT_PHONE_API_KEY in environment.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 3. Confirmation check for medium-risk tool
        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_checked",
                input_type="phone",
                input_value=raw_phone,
                error_message="Medium-risk external phone enrichment requires explicit operator confirmation before query dispatch.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 4. Basic input check
        digits = "".join(c for c in raw_phone if c.isdigit())
        if len(digits) < 4:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type="phone",
                input_value=raw_phone,
                error_message=f"Phone number '{raw_phone}' is too short or invalid.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 5. Check cache
        cache_key = f"abstract_phone:{digits}"
        cached = get_osint_cached_response(cache_key, settings.OSINT_CACHE_TTL_SECONDS)
        if cached is not None:
            return self._parse_response(raw_phone, cached, cached=True)

        # 6. Call API
        url = f"https://phonevalidation.abstractapi.com/v1/?api_key={api_key}&phone={urllib.parse.quote(raw_phone)}"
        retries = 2
        attempt = 0
        response_data: dict[str, Any] = {}
        last_exception: Exception | None = None
        status_code = 200

        while attempt <= retries:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(url)
                    status_code = resp.status_code

                    if resp.status_code == 200:
                        try:
                            response_data = resp.json()
                        except Exception:
                            return OSINTToolOutput(
                                provider_name=self.metadata.name,
                                status="error",
                                input_type="phone",
                                input_value=raw_phone,
                                error_message="Received malformed JSON response from Abstract Phone API.",
                                disclaimer=self.metadata.limitations_disclaimer,
                            )
                        break
                    elif resp.status_code == 429:
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="quota_exceeded",
                            input_type="phone",
                            input_value=raw_phone,
                            error_message="Abstract Phone API quota or rate limit exceeded (HTTP 429).",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
                    elif resp.status_code in (401, 403):
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="blocked",
                            input_type="phone",
                            input_value=raw_phone,
                            error_message="Abstract Phone API authentication failed: Invalid or unauthorized key.",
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
                            input_type="phone",
                            input_value=raw_phone,
                            error_message=f"Abstract Phone API returned HTTP {resp.status_code}.",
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
            err_msg = f"Abstract Phone API request failed after {retries + 1} attempts."
            if isinstance(last_exception, httpx.TimeoutException):
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="timeout",
                    input_type="phone",
                    input_value=raw_phone,
                    error_message=f"{err_msg} Last error: Timeout connecting to Abstract Phone API.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="phone",
                input_value=raw_phone,
                error_message=f"{err_msg} HTTP status: {status_code}. Last error: {last_exception!s}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        set_osint_cached_response(cache_key, self.metadata.name, response_data)
        log_osint_usage(self.metadata.name)

        return self._parse_response(raw_phone, response_data, cached=False)

    def _parse_response(
        self, original_phone: str, data: dict[str, Any], cached: bool
    ) -> OSINTToolOutput:
        is_valid = data.get("valid", False)
        phone_format = data.get("format", {}) if isinstance(data.get("format"), dict) else {}
        country_info = data.get("country", {}) if isinstance(data.get("country"), dict) else {}

        international = phone_format.get("international") or original_phone
        national = phone_format.get("national") or original_phone
        country_name = country_info.get("name") or "Unknown"
        country_code = country_info.get("code") or "UNKNOWN"
        carrier_name = data.get("carrier") or "Unknown Carrier"
        line_type = (data.get("type") or "UNKNOWN").upper()
        location_city = data.get("location") or ""

        snippet = (
            f"E.164: {international} | Valid: {is_valid} | Region: {country_code} ({country_name}, {location_city}) | "
            f"Line Type: {line_type} | Carrier: {carrier_name}"
        )

        normalized_fields: dict[str, Any] = {
            "international": international,
            "national": national,
            "country_name": country_name,
            "region_iso": country_code,
            "line_type": line_type,
            "carrier": carrier_name,
            "location": location_city,
            "is_valid": is_valid,
        }

        limitations = [
            self.metadata.limitations_disclaimer,
            "Cloud carrier data reflects telecom registry lookups and may be delayed on recently ported numbers.",
        ]

        phone_result = PhoneLookupResult(
            original_input=original_phone,
            normalized_e164=international if is_valid else None,
            region=country_code,
            possible=is_valid,
            valid=is_valid,
            number_type=line_type,
            carrier=carrier_name,
            source="cloud",
            provider=self.metadata.name,
            confidence="medium" if is_valid else "low",
            limitations=limitations,
            status="success" if is_valid else "partial",
        )

        evidence_item = OSINTEvidenceData(
            source_url="https://api.abstractapi.com/v1/phone-validation",
            source_domain="abstractapi.com",
            source_type="phone_metadata",
            title=f"Abstract Phone Validation: {international} ({country_code})",
            snippet_or_excerpt=snippet,
            raw_data=phone_result.model_dump(),
            normalized_fields=normalized_fields,
            confidence="medium" if is_valid else "low",
            limitations=limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="success" if is_valid else "partial",
            input_type="phone",
            input_value=original_phone,
            evidence_items=[evidence_item],
            cached=cached,
            disclaimer=self.metadata.limitations_disclaimer,
        )

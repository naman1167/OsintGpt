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


class NumlookupAdapter(OSINTToolProvider):
    """
    Adapter for NumLookupAPI (EverAPI).
    Provides optional phone validation, carrier, line type, country, and location data.
    """

    metadata = OSINTToolMetadata(
        name="numlookup",
        display_name="NumLookupAPI",
        description="Optional cloud numbering verification and carrier lookup via NumLookupAPI.",
        supported_inputs=["phone"],
        risk_level="medium",
        required_api_keys=["NUMLOOKUP_API_KEY"],
        rate_limit_per_minute=30,
        default_cache_ttl=86400,
        terms_url="https://numlookupapi.com/terms",
        privacy_notes="Transmits target phone number to NumLookupAPI. Requires user confirmation.",
        limitations_disclaimer="NumLookupAPI data reflects carrier database allocations only. Strictly does not prove subscriber name or identity.",
    )

    async def health_check(self) -> bool:
        if not (settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_NUMLOOKUP):
            return False
        return bool(settings.NUMLOOKUP_API_KEY)

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_phone = tool_input.value.strip()

        # 1. Enabled check
        if not (settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_NUMLOOKUP):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="disabled",
                input_type="phone",
                input_value=raw_phone,
                error_message="NumLookupAPI adapter is disabled. Enable with ENABLE_NUMLOOKUP=true.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 2. Key configuration check
        api_key = settings.NUMLOOKUP_API_KEY
        if not api_key:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_configured",
                input_type="phone",
                input_value=raw_phone,
                error_message="NumLookupAPI key is missing. Set NUMLOOKUP_API_KEY in environment.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 3. User confirmation check
        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_checked",
                input_type="phone",
                input_value=raw_phone,
                error_message="Medium-risk external phone lookup requires explicit operator confirmation before query dispatch.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 4. Input validation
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

        # 5. Cache check
        cache_key = f"numlookup:{digits}"
        cached = get_osint_cached_response(cache_key, settings.OSINT_CACHE_TTL_SECONDS)
        if cached is not None:
            return self._parse_response(raw_phone, cached, cached=True)

        # 6. HTTP API Request
        url = f"https://api.numlookupapi.com/v1/validate/{urllib.parse.quote(raw_phone)}?apikey={api_key}"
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
                                error_message="Received malformed JSON response from NumLookupAPI.",
                                disclaimer=self.metadata.limitations_disclaimer,
                            )
                        break
                    elif resp.status_code == 429:
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="quota_exceeded",
                            input_type="phone",
                            input_value=raw_phone,
                            error_message="NumLookupAPI quota or rate limit exceeded (HTTP 429).",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
                    elif resp.status_code in (401, 403):
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="blocked",
                            input_type="phone",
                            input_value=raw_phone,
                            error_message="NumLookupAPI key unauthorized or blocked.",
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
                            error_message=f"NumLookupAPI returned HTTP {resp.status_code}.",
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
            err_msg = f"NumLookupAPI request failed after {retries + 1} attempts."
            if isinstance(last_exception, httpx.TimeoutException):
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="timeout",
                    input_type="phone",
                    input_value=raw_phone,
                    error_message=f"{err_msg} Timeout connecting to NumLookupAPI.",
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
        international_format = data.get("international_format") or original_phone
        national_format = data.get("national_format") or original_phone
        country_code = data.get("country_code") or "UNKNOWN"
        country_name = data.get("country_name") or "Unknown"
        location = data.get("location") or ""
        carrier_name = data.get("carrier") or "Unknown Carrier"
        line_type = (data.get("line_type") or "UNKNOWN").upper()

        snippet = (
            f"E.164: {international_format} | Valid: {is_valid} | Region: {country_code} ({country_name}, {location}) | "
            f"Line Type: {line_type} | Carrier: {carrier_name}"
        )

        normalized_fields: dict[str, Any] = {
            "international": international_format,
            "national": national_format,
            "country_name": country_name,
            "region_iso": country_code,
            "location": location,
            "line_type": line_type,
            "carrier": carrier_name,
            "is_valid": is_valid,
        }

        limitations = [
            self.metadata.limitations_disclaimer,
            "NumLookupAPI carrier data reflects telecom block assignment databases only.",
        ]

        phone_result = PhoneLookupResult(
            original_input=original_phone,
            normalized_e164=international_format if is_valid else None,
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
            source_url="https://api.numlookupapi.com/v1/validate",
            source_domain="numlookupapi.com",
            source_type="phone_metadata",
            title=f"NumLookup Intelligence: {international_format} ({country_code})",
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

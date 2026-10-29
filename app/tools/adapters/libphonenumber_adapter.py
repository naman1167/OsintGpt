from typing import Any

import phonenumbers
from phonenumbers import PhoneNumberType, carrier, geocoder

from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTStatus,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

NUMBER_TYPE_MAP: dict[int, str] = {
    PhoneNumberType.FIXED_LINE: "FIXED_LINE",
    PhoneNumberType.MOBILE: "MOBILE",
    PhoneNumberType.FIXED_LINE_OR_MOBILE: "FIXED_LINE_OR_MOBILE",
    PhoneNumberType.TOLL_FREE: "TOLL_FREE",
    PhoneNumberType.PREMIUM_RATE: "PREMIUM_RATE",
    PhoneNumberType.SHARED_COST: "SHARED_COST",
    PhoneNumberType.VOIP: "VOIP",
    PhoneNumberType.PERSONAL_NUMBER: "PERSONAL_NUMBER",
    PhoneNumberType.PAGER: "PAGER",
    PhoneNumberType.UAN: "UAN",
    PhoneNumberType.VOICEMAIL: "VOICEMAIL",
    PhoneNumberType.UNKNOWN: "UNKNOWN",
}


class LibphonenumberAdapter(OSINTToolProvider):
    """
    Adapter for Google's libphonenumber (via python-phonenumbers).
    Parses phone numbers, validates E.164 syntax, and extracts carrier/line type metadata locally.
    """

    metadata = OSINTToolMetadata(
        name="libphonenumber",
        display_name="libphonenumber Phone Metadata",
        description="Local phone number formatting, validation, country plan, and telecom line type extraction.",
        supported_inputs=["phone"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=1000,
        default_cache_ttl=86400,
        terms_url="https://github.com/google/libphonenumber",
        privacy_notes="100% local processing. No network calls or data transmission.",
        limitations_disclaimer="Numbering metadata reflects telecom routing and country plan assignments only. Strictly does not prove subscriber name, identity, or physical location.",
    )

    async def health_check(self) -> bool:
        """
        Validates that phonenumbers library is available locally.
        """
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        """
        Parses and extracts metadata from phone input string.
        """
        raw_val = tool_input.value.strip()

        # Reject non-numeric/empty
        digits_only = "".join(c for c in raw_val if c.isdigit())
        if len(digits_only) < 4:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="phone",
                input_value=raw_val,
                error_message=f"Phone number '{raw_val}' is too short or invalid.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # Normalize with leading '+' if missing but starts with country code or national digits
        candidate_phone = raw_val if raw_val.startswith("+") else f"+{raw_val}"

        try:
            parsed = phonenumbers.parse(candidate_phone, None)
        except phonenumbers.NumberParseException as e:
            # Try parsing with default region fallback (e.g. US or international)
            try:
                parsed = phonenumbers.parse(raw_val, "US")
            except Exception:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="error",
                    input_type="phone",
                    input_value=raw_val,
                    error_message=f"Failed to parse phone number: {e!s}",
                    disclaimer=self.metadata.limitations_disclaimer,
                )

        is_valid = phonenumbers.is_valid_number(parsed)
        is_possible = phonenumbers.is_possible_number(parsed)

        e164_format = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        international_format = phonenumbers.format_number(
            parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL
        )
        national_format = phonenumbers.format_number(
            parsed, phonenumbers.PhoneNumberFormat.NATIONAL
        )

        country_code = parsed.country_code
        national_number = str(parsed.national_number)
        region_iso = phonenumbers.region_code_for_number(parsed) or "UNKNOWN"

        num_type_code = phonenumbers.number_type(parsed)
        line_type = NUMBER_TYPE_MAP.get(num_type_code, "UNKNOWN")

        carrier_name = carrier.name_for_number(parsed, "en") or "Unknown Carrier"
        location_desc = geocoder.description_for_number(parsed, "en") or "Unknown Region"

        snippet = (
            f"E.164: {e164_format} | Valid: {is_valid} | Region: {region_iso} ({location_desc}) | "
            f"Line Type: {line_type} | Carrier: {carrier_name}"
        )

        normalized_fields: dict[str, Any] = {
            "e164": e164_format,
            "international": international_format,
            "national": national_format,
            "country_code": country_code,
            "national_number": national_number,
            "region_iso": region_iso,
            "location_description": location_desc,
            "line_type": line_type,
            "carrier": carrier_name,
            "is_valid": is_valid,
            "is_possible": is_possible,
        }

        limitations = [
            self.metadata.limitations_disclaimer,
            "Ported numbers may operate on a different network than original allocation plan.",
            "VOIP numbers can be generated programmatically without physical SIM cards.",
        ]

        evidence_item = OSINTEvidenceData(
            source_url="local://libphonenumber",
            source_domain="local",
            source_type="phone_metadata",
            title=f"Phone Metadata: {e164_format} ({region_iso})",
            snippet_or_excerpt=snippet,
            raw_data=normalized_fields,
            normalized_fields=normalized_fields,
            confidence="low",
            limitations=limitations,
        )

        status_result: OSINTStatus = "success" if is_valid or is_possible else "partial"

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="8.13.0",
            status=status_result,
            input_type="phone",
            input_value=raw_val,
            evidence_items=[evidence_item],
            cached=False,
            disclaimer=self.metadata.limitations_disclaimer,
        )

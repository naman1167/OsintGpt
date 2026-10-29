from typing import Any

import phonenumbers
from phonenumbers import PhoneNumberType, carrier, geocoder, timezone

from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTStatus,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
    PhoneLookupResult,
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


class PhonePhonenumbersAdapter(OSINTToolProvider):
    """
    Primary local verified adapter for Google's libphonenumber (via python-phonenumbers).
    Parses phone numbers, validates E.164 syntax, extracts country/region metadata, line types,
    timezones, and carrier allocations with zero external network requests.
    """

    metadata = OSINTToolMetadata(
        name="phone_phonenumbers",
        display_name="python-phonenumbers Local Metadata",
        description="Local phone number formatting, validation, country plan, time zones, and line type extraction.",
        supported_inputs=["phone"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=1000,
        default_cache_ttl=86400,
        terms_url="https://github.com/daviddrysdale/python-phonenumbers",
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
        Parses and extracts metadata from phone input string locally.
        """
        raw_val = tool_input.value.strip()

        # Basic rejection of non-numeric / short input
        digits_only = "".join(c for c in raw_val if c.isdigit())
        if len(digits_only) < 4:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type="phone",
                input_value=raw_val,
                error_message=f"Phone number '{raw_val}' is too short or invalid.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        parsed = None
        # Smart parsing for un-prefixed numbers
        if not raw_val.startswith("+"):
            # 1. Check Indian 10-digit mobile pattern
            if len(digits_only) == 10 and digits_only[0] in "6789":
                try:
                    p_in = phonenumbers.parse(digits_only, "IN")
                    if phonenumbers.is_valid_number(p_in):
                        parsed = p_in
                except Exception:
                    pass
            elif len(digits_only) == 11 and digits_only.startswith("0") and digits_only[1] in "6789":
                try:
                    p_in = phonenumbers.parse(digits_only[1:], "IN")
                    if phonenumbers.is_valid_number(p_in):
                        parsed = p_in
                except Exception:
                    pass

            # 2. Try candidate +{raw_val} if not already resolved as valid
            if parsed is None:
                try:
                    p_cand = phonenumbers.parse(f"+{digits_only}", None)
                    if phonenumbers.is_valid_number(p_cand):
                        parsed = p_cand
                except Exception:
                    pass

        if parsed is None:
            candidate_phone = raw_val if raw_val.startswith("+") else f"+{raw_val}"
            try:
                parsed = phonenumbers.parse(candidate_phone, None)
            except phonenumbers.NumberParseException:
                try:
                    parsed = phonenumbers.parse(raw_val, "US")
                except Exception as e:
                    return OSINTToolOutput(
                        provider_name=self.metadata.name,
                        status="invalid_input",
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
        rfc3966_format = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.RFC3966)

        country_code = parsed.country_code
        national_number = str(parsed.national_number)
        region_iso = phonenumbers.region_code_for_number(parsed) or "UNKNOWN"

        num_type_code = phonenumbers.number_type(parsed)
        line_type = NUMBER_TYPE_MAP.get(num_type_code, "UNKNOWN")

        carrier_name = carrier.name_for_number(parsed, "en") or "Unknown Carrier"
        location_desc = geocoder.description_for_number(parsed, "en") or "Unknown Region"

        # Timezones
        tz_tuple = timezone.time_zones_for_number(parsed)
        timezones_list = list(tz_tuple) if tz_tuple else []

        status_result: OSINTStatus = "success" if is_valid or is_possible else "partial"

        snippet = (
            f"E.164: {e164_format} | Valid: {is_valid} | Region: {region_iso} ({location_desc}) | "
            f"Line Type: {line_type} | Carrier: {carrier_name} | Timezones: {', '.join(timezones_list) or 'N/A'}"
        )

        normalized_fields: dict[str, Any] = {
            "e164": e164_format,
            "international": international_format,
            "national": national_format,
            "rfc3966": rfc3966_format,
            "country_code": country_code,
            "national_number": national_number,
            "region_iso": region_iso,
            "location_description": location_desc,
            "line_type": line_type,
            "carrier": carrier_name,
            "timezones": timezones_list,
            "is_valid": is_valid,
            "is_possible": is_possible,
        }

        limitations = [
            self.metadata.limitations_disclaimer,
            "Ported numbers may operate on a different network than original allocation plan.",
            "VOIP numbers can be generated programmatically without physical SIM cards.",
            "Timezones represent standard time zones across the dialing region, not real-time GPS.",
        ]

        # Populate structured PhoneLookupResult
        phone_result = PhoneLookupResult(
            original_input=raw_val,
            normalized_e164=e164_format if is_possible else None,
            country_code=country_code,
            region=region_iso,
            possible=is_possible,
            valid=is_valid,
            number_type=line_type,
            carrier=carrier_name,
            timezones=timezones_list,
            source="local",
            provider=self.metadata.name,
            confidence="high" if is_valid else "low",
            limitations=limitations,
            status=status_result,
        )

        evidence_item = OSINTEvidenceData(
            source_url="local://phonenumbers",
            source_domain="local",
            source_type="phone_metadata",
            title=f"Phone Intelligence: {e164_format} ({region_iso})",
            snippet_or_excerpt=snippet,
            raw_data=phone_result.model_dump(),
            normalized_fields=normalized_fields,
            confidence="high" if is_valid else "low",
            limitations=limitations,
        )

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

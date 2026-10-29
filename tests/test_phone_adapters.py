from unittest.mock import patch

import httpx
import pytest

from app.config import settings
from app.core.secure_logging import mask_phone_number
from app.tools.adapters.abstract_phone_adapter import AbstractPhoneAdapter
from app.tools.adapters.numlookup_adapter import NumlookupAdapter
from app.tools.adapters.numverify_adapter import NumverifyAdapter
from app.tools.adapters.phone_phonenumbers_adapter import PhonePhonenumbersAdapter
from app.tools.adapters.veriphone_adapter import VeriphoneAdapter
from app.tools.osint_base import OSINTToolInput
from app.tools.registry import get_osint_tool_provider

# ============================================================================
# 1. LOCAL PYTHON-PHONENUMBERS ADAPTER TESTS
# ============================================================================


@pytest.mark.asyncio
async def test_phonenumbers_valid_us_number() -> None:
    adapter = PhonePhonenumbersAdapter()
    out = await adapter.execute(OSINTToolInput(input_type="phone", value="+1 (650) 253-0000"))

    assert out.status == "success"
    assert len(out.evidence_items) == 1
    ev = out.evidence_items[0]
    assert ev.normalized_fields["e164"] == "+16502530000"
    assert ev.normalized_fields["region_iso"] == "US"
    assert ev.normalized_fields["is_valid"] is True
    assert "America/Los_Angeles" in ev.normalized_fields["timezones"]
    assert "Strictly does not prove subscriber name" in ev.limitations[0]


@pytest.mark.asyncio
async def test_phonenumbers_valid_india_number() -> None:
    adapter = PhonePhonenumbersAdapter()
    out = await adapter.execute(OSINTToolInput(input_type="phone", value="+91 22 2202 0000"))

    assert out.status == "success"
    ev = out.evidence_items[0]
    assert ev.normalized_fields["e164"] == "+912222020000"
    assert ev.normalized_fields["region_iso"] == "IN"
    assert (
        "Asia/Kolkata" in ev.normalized_fields["timezones"]
        or "Asia/Calcutta" in ev.normalized_fields["timezones"]
    )


@pytest.mark.asyncio
async def test_phonenumbers_valid_uk_number() -> None:
    adapter = PhonePhonenumbersAdapter()
    out = await adapter.execute(OSINTToolInput(input_type="phone", value="+44 20 7946 0991"))

    assert out.status == "success"
    ev = out.evidence_items[0]
    assert ev.normalized_fields["e164"] == "+442079460991"
    assert ev.normalized_fields["region_iso"] == "GB"
    assert "Europe/London" in ev.normalized_fields["timezones"]


@pytest.mark.asyncio
async def test_phonenumbers_invalid_and_malformed() -> None:
    adapter = PhonePhonenumbersAdapter()

    # Short number
    out_short = await adapter.execute(OSINTToolInput(input_type="phone", value="12"))
    assert out_short.status == "invalid_input"
    assert "too short or invalid" in (out_short.error_message or "").lower()

    # Non-numeric
    out_malformed = await adapter.execute(
        OSINTToolInput(input_type="phone", value="abc_invalid_phone")
    )
    assert out_malformed.status == "invalid_input"


# ============================================================================
# 2. ABSTRACT PHONE ADAPTER TESTS (MOCKED)
# ============================================================================


@pytest.mark.asyncio
async def test_abstract_phone_disabled() -> None:
    adapter = AbstractPhoneAdapter()
    with (
        patch.object(settings, "ENABLE_ABSTRACT_PHONE", False),
        patch.object(settings, "ENABLE_OPTIONAL_TOOLS", False),
    ):
        out = await adapter.execute(OSINTToolInput(input_type="phone", value="+16502530000"))
        assert out.status == "disabled"


@pytest.mark.asyncio
async def test_abstract_phone_missing_key() -> None:
    adapter = AbstractPhoneAdapter()
    with (
        patch.object(settings, "ENABLE_ABSTRACT_PHONE", True),
        patch.object(settings, "ABSTRACT_PHONE_API_KEY", None),
    ):
        out = await adapter.execute(OSINTToolInput(input_type="phone", value="+16502530000"))
        assert out.status == "not_configured"


@pytest.mark.asyncio
async def test_abstract_phone_confirmation_required() -> None:
    adapter = AbstractPhoneAdapter()
    with (
        patch.object(settings, "ENABLE_ABSTRACT_PHONE", True),
        patch.object(settings, "ABSTRACT_PHONE_API_KEY", "test_key_123"),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=False)
        )
        assert out.status == "not_checked"


@pytest.mark.asyncio
async def test_abstract_phone_success_and_caching() -> None:
    adapter = AbstractPhoneAdapter()
    mock_payload = {
        "phone": "16502530000",
        "valid": True,
        "format": {"international": "+1 650-253-0000", "national": "(650) 253-0000"},
        "country": {"code": "US", "name": "United States"},
        "location": "Mountain View",
        "type": "landline",
        "carrier": "Google LLC",
    }

    with (
        patch.object(settings, "ENABLE_ABSTRACT_PHONE", True),
        patch.object(settings, "ABSTRACT_PHONE_API_KEY", "valid_key"),
        patch(
            "httpx.AsyncClient.get", return_value=httpx.Response(status_code=200, json=mock_payload)
        ) as mock_get,
        patch(
            "app.tools.adapters.abstract_phone_adapter.get_osint_cached_response", return_value=None
        ),
        patch(
            "app.tools.adapters.abstract_phone_adapter.set_osint_cached_response"
        ) as mock_set_cache,
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )

        assert out.status == "success"
        assert len(out.evidence_items) == 1
        ev = out.evidence_items[0]
        assert ev.normalized_fields["carrier"] == "Google LLC"
        assert ev.normalized_fields["line_type"] == "LANDLINE"
        assert mock_get.call_count == 1
        assert mock_set_cache.call_count == 1


# ============================================================================
# 3. NUMVERIFY ADAPTER TESTS (MOCKED)
# ============================================================================


@pytest.mark.asyncio
async def test_numverify_success() -> None:
    adapter = NumverifyAdapter()
    mock_payload = {
        "valid": True,
        "number": "16502530000",
        "local_format": "6502530000",
        "international_format": "+16502530000",
        "country_code": "US",
        "country_name": "United States of America",
        "location": "California",
        "carrier": "Level 3 Communications",
        "line_type": "landline",
    }

    with (
        patch.object(settings, "ENABLE_NUMVERIFY", True),
        patch.object(settings, "NUMVERIFY_API_KEY", "numverify_key"),
        patch(
            "httpx.AsyncClient.get", return_value=httpx.Response(status_code=200, json=mock_payload)
        ),
        patch("app.tools.adapters.numverify_adapter.get_osint_cached_response", return_value=None),
        patch("app.tools.adapters.numverify_adapter.set_osint_cached_response"),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )

        assert out.status == "success"
        ev = out.evidence_items[0]
        assert ev.normalized_fields["carrier"] == "Level 3 Communications"
        assert ev.normalized_fields["region_iso"] == "US"


@pytest.mark.asyncio
async def test_numverify_error_in_200_payload() -> None:
    adapter = NumverifyAdapter()
    mock_error_payload = {
        "success": False,
        "error": {"code": 104, "info": "Monthly usage limit has been reached."},
    }

    with (
        patch.object(settings, "ENABLE_NUMVERIFY", True),
        patch.object(settings, "NUMVERIFY_API_KEY", "numverify_key"),
        patch(
            "httpx.AsyncClient.get",
            return_value=httpx.Response(status_code=200, json=mock_error_payload),
        ),
        patch("app.tools.adapters.numverify_adapter.get_osint_cached_response", return_value=None),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )
        assert out.status == "quota_exceeded"
        assert "quota exceeded" in (out.error_message or "").lower()


# ============================================================================
# 4. NUMLOOKUP & VERIPHONE ADAPTER TESTS (MOCKED)
# ============================================================================


@pytest.mark.asyncio
async def test_numlookup_success() -> None:
    adapter = NumlookupAdapter()
    mock_payload = {
        "valid": True,
        "number": "16502530000",
        "local_format": "6502530000",
        "international_format": "+16502530000",
        "country_code": "US",
        "country_name": "United States",
        "carrier": "Verizon Wireless",
        "line_type": "mobile",
    }

    with (
        patch.object(settings, "ENABLE_NUMLOOKUP", True),
        patch.object(settings, "NUMLOOKUP_API_KEY", "numlookup_key"),
        patch(
            "httpx.AsyncClient.get", return_value=httpx.Response(status_code=200, json=mock_payload)
        ),
        patch("app.tools.adapters.numlookup_adapter.get_osint_cached_response", return_value=None),
        patch("app.tools.adapters.numlookup_adapter.set_osint_cached_response"),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )
        assert out.status == "success"
        assert out.evidence_items[0].normalized_fields["carrier"] == "Verizon Wireless"


@pytest.mark.asyncio
async def test_veriphone_success() -> None:
    adapter = VeriphoneAdapter()
    mock_payload = {
        "status": "success",
        "phone": "+16502530000",
        "phone_valid": True,
        "phone_type": "landline",
        "carrier": "Google Voice",
        "country": "United States",
        "country_code": "US",
        "country_prefix": "1",
        "international_number": "+1 650-253-0000",
        "local_number": "650-253-0000",
    }

    with (
        patch.object(settings, "ENABLE_VERIPHONE", True),
        patch.object(settings, "VERIPHONE_API_KEY", "veriphone_key"),
        patch(
            "httpx.AsyncClient.get", return_value=httpx.Response(status_code=200, json=mock_payload)
        ),
        patch("app.tools.adapters.veriphone_adapter.get_osint_cached_response", return_value=None),
        patch("app.tools.adapters.veriphone_adapter.set_osint_cached_response"),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="phone", value="+16502530000", user_confirmed=True)
        )
        assert out.status == "success"
        assert out.evidence_items[0].normalized_fields["carrier"] == "Google Voice"


# ============================================================================
# 5. PRIVACY & SAFETY TESTS
# ============================================================================


def test_phone_number_masking() -> None:
    # US number
    assert mask_phone_number("+16502530000") == "+1********00"
    # India number (12 digits -> +91 + 8 asterisks + 10)
    assert mask_phone_number("+919876543210") == "+91********10"
    # UK number (12 digits -> +44 + 8 asterisks + 91)
    assert mask_phone_number("+442079460991") == "+44********91"
    # Short
    assert mask_phone_number("123") == "****"


def test_catalogue_only_tools_cannot_be_executed() -> None:
    assert get_osint_tool_provider("phoneintel") is None
    assert get_osint_tool_provider("telephone_osint_collection") is None
    assert get_osint_tool_provider("social_mapper") is None

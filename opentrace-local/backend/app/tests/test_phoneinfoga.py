"""
OpenTrace Local — PhoneInfoga Unit Tests.
100% mocked — no real network calls, no real binary invocations.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.phoneinfoga import PhoneInfogaAdapter, mask_phone

# ── Phone masking tests ───────────────────────────────────────────────────────

def test_mask_phone_indian() -> None:
    result = mask_phone("+919876543210")
    assert result.startswith("+")
    assert result.endswith("3210")
    assert "*" in result


def test_mask_phone_us() -> None:
    result = mask_phone("+16502530000")
    assert result.startswith("+")
    assert result.endswith("0000")
    assert "*" in result


def test_mask_phone_short() -> None:
    result = mask_phone("+1234")
    # Last 4 shown, rest hidden
    assert "1234" in result


def test_mask_phone_no_plus() -> None:
    result = mask_phone("9876543210")
    assert "3210" in result
    assert "*" in result


# ── Binary missing tests ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_phoneinfoga_binary_missing_no_docker() -> None:
    adapter = PhoneInfogaAdapter()
    with (
        patch("shutil.which", return_value=None),
    ):
        findings = await adapter.run("inv_1", "ind_1", "phone", "+919876543210")
    assert findings[0].status == "not_configured"
    assert findings[0].identity_claim is False
    assert "brew install phoneinfoga" in findings[0].warnings[0]


# ── Invalid phone number tests ────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_phoneinfoga_invalid_number_rejected() -> None:
    adapter = PhoneInfogaAdapter()
    findings = await adapter.run("inv_1", "ind_1", "phone", "not-a-phone")
    assert findings[0].status == "error"
    assert findings[0].identity_claim is False


@pytest.mark.asyncio
async def test_phoneinfoga_empty_number_rejected() -> None:
    adapter = PhoneInfogaAdapter()
    findings = await adapter.run("inv_1", "ind_1", "phone", "")
    assert findings[0].status == "error"
    assert findings[0].identity_claim is False


# ── Valid number: binary available ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_phoneinfoga_valid_number_json_output() -> None:
    adapter = PhoneInfogaAdapter()

    mock_json = json.dumps({
        "country": "India",
        "countryCode": "IN",
        "carrier": "Jio",
        "lineType": "mobile",
        "scanners": {},
    }).encode()

    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(mock_json, b""))
    fake_proc.returncode = 0

    with (
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "phone", "+919876543210")

    assert len(findings) >= 1
    f = findings[0]
    assert f.status == "success"
    assert f.provider == "phoneinfoga"
    assert f.identity_claim is False
    assert "India" in f.observed_value
    assert "Jio" in f.observed_value
    # Verify number is masked in observed_value (should NOT contain full number)
    assert "+919876543210" not in f.observed_value


# ── Timeout test ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_phoneinfoga_timeout() -> None:
    adapter = PhoneInfogaAdapter()

    async def hang(*args, **kwargs):
        raise TimeoutError()

    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(side_effect=TimeoutError())
    fake_proc.kill = AsyncMock()
    fake_proc.wait = AsyncMock()

    with (
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
        patch("asyncio.wait_for", side_effect=TimeoutError()),
    ):
        findings = await adapter.run("inv_1", "ind_1", "phone", "+919876543210")

    assert findings[0].status == "error"
    assert "timed out" in findings[0].observed_value.lower()
    assert findings[0].identity_claim is False


# ── Rate limit detection ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_phoneinfoga_rate_limit_detected() -> None:
    adapter = PhoneInfogaAdapter()

    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(
        b"",
        b"HTTP 429: Too many requests. Rate limit exceeded.",
    ))
    fake_proc.returncode = 1

    with (
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "phone", "+919876543210")

    assert findings[0].status == "rate_limited"
    assert findings[0].identity_claim is False
    # Verify no aggressive bypass (no proxy rotation mentioned)
    assert not any("rotation" in w.lower() for w in findings[0].warnings)


# ── Private identity not in output ───────────────────────────────────────────

@pytest.mark.asyncio
async def test_phoneinfoga_no_private_identity_output() -> None:
    adapter = PhoneInfogaAdapter()

    mock_json = json.dumps({
        "country": "India",
        "countryCode": "IN",
        "carrier": "Airtel",
        "lineType": "mobile",
        "localFormat": "9999999999",
        "internationalFormat": "+919999999999",
        "scanners": {},
    }).encode()

    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(mock_json, b""))
    fake_proc.returncode = 0

    with (
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "phone", "+919999999999")

    for f in findings:
        # Should never claim subscriber identity
        assert f.identity_claim is False
        # Should never use "owner", "belongs to", "subscriber name"
        sensitive_terms = ["owner", "belongs to", "subscriber name", "kyc", "private"]
        for term in sensitive_terms:
            assert term not in f.observed_value.lower()


# ── Scanner results parsing ───────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_phoneinfoga_scanner_results_parsed() -> None:
    adapter = PhoneInfogaAdapter()

    mock_json = json.dumps({
        "country": "US",
        "countryCode": "US",
        "carrier": "T-Mobile",
        "lineType": "mobile",
        "scanners": {
            "numverify": {
                "results": [
                    {"link": "https://example-source.com/phone/123", "title": "Public mention"}
                ]
            }
        },
    }).encode()

    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(mock_json, b""))
    fake_proc.returncode = 0

    with (
        patch("shutil.which", return_value="/usr/local/bin/phoneinfoga"),
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "phone", "+16502530000")

    # Should have at least 2 findings: metadata + scanner result
    assert len(findings) >= 2
    urls = [f.source_url for f in findings if f.source_url]
    assert any("example-source.com" in u for u in urls)
    for f in findings:
        assert f.identity_claim is False

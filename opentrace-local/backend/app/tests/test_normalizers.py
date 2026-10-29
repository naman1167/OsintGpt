"""
OpenTrace Local — Normalizer & Type Detector Unit Tests.
"""

from __future__ import annotations

from app.normalization.normalizers import (
    compute_sha256,
    detect_and_normalize_indicator,
    normalize_crypto_address,
    normalize_domain,
    normalize_email,
    normalize_phone,
    normalize_upi_vpa,
    normalize_url,
    normalize_username,
)


def test_normalize_username() -> None:
    assert normalize_username("@target_user") == "target_user"
    assert normalize_username("https://instagram.com/target_user/") == "target_user"
    assert normalize_username("  simple_user  ") == "simple_user"


def test_normalize_email() -> None:
    assert normalize_email("  Test.User@Example.COM ") == "test.user@example.com"


def test_normalize_phone() -> None:
    assert normalize_phone("+1 (555) 019-2834") == "+15550192834"
    assert normalize_phone("09876 543210") == "09876543210"


def test_normalize_domain() -> None:
    assert normalize_domain("https://www.sub.example.com/path?q=1") == "sub.example.com"
    assert normalize_domain("WWW.Example.Org.") == "example.org"


def test_normalize_url() -> None:
    assert normalize_url("example.com/login") == "https://example.com/login"
    assert normalize_url("https://secure.site.com/view") == "https://secure.site.com/view"


def test_normalize_crypto_address() -> None:
    assert (
        normalize_crypto_address("0xAbC1234567890123456789012345678901234567")
        == "0xabc1234567890123456789012345678901234567"
    )
    assert (
        normalize_crypto_address("bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq")
        == "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
    )


def test_normalize_upi_vpa() -> None:
    assert normalize_upi_vpa("Merchant.Store@OkAxis") == "merchant.store@okaxis"


def test_detect_and_normalize_indicator() -> None:
    # Email
    t, v, h = detect_and_normalize_indicator("investigator@proton.me")
    assert t == "email"
    assert v == "investigator@proton.me"
    assert h == compute_sha256("investigator@proton.me")

    # Domain
    t, v, _ = detect_and_normalize_indicator("suspicious-login.bank.com")
    assert t == "domain"
    assert v == "suspicious-login.bank.com"

    # URL
    t, v, _ = detect_and_normalize_indicator("https://phish.example.com/verify?id=123")
    assert t == "url"

    # IP
    t, v, _ = detect_and_normalize_indicator("93.184.216.34")
    assert t == "ip"

    # Crypto EVM
    t, v, _ = detect_and_normalize_indicator("0xd8da6bf26964af9d7eed9e03e53415d37aa96045")
    assert t == "crypto_address"

    # Phone
    t, v, _ = detect_and_normalize_indicator("+1-800-555-0199")
    assert t == "phone"

    # Username fallback
    t, v, _ = detect_and_normalize_indicator("target_scam_handle")
    assert t == "username"
    assert v == "target_scam_handle"

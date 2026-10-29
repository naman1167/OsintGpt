"""Unit tests for sensitive_data_policy.py — classification, Luhn algorithm check, bulk email block, and redaction."""

from app.core.sensitive_data_policy import (
    _is_luhn_valid,
    redact_sensitive_text,
    validate_sensitive_input,
)


class TestLuhnAlgorithm:
    def test_valid_visa_number(self) -> None:
        # Standard test card number for Visa (Luhn valid)
        assert _is_luhn_valid("4532015112830366")

    def test_invalid_card_number(self) -> None:
        assert not _is_luhn_valid("4532015112830367")

    def test_short_string(self) -> None:
        assert not _is_luhn_valid("12345")


class TestValidateSensitiveInput:
    def test_clean_input_passes(self) -> None:
        result = validate_sensitive_input("example.com")
        assert not result.is_sensitive
        assert result.category is None

    def test_stripe_secret_key_rejected(self) -> None:
        result = validate_sensitive_input("sk_live_51abcdefghijklmnopqrstuvwxyz123456789")
        assert result.is_sensitive
        assert result.category == "api_key_or_token"

    def test_aws_access_key_rejected(self) -> None:
        result = validate_sensitive_input("AKIAIOSFODNN7EXAMPLE")
        assert result.is_sensitive
        assert result.category == "api_key_or_token"

    def test_github_token_rejected(self) -> None:
        result = validate_sensitive_input("ghp_1234567890abcdefghijklmnopqrstuvwxyz")
        assert result.is_sensitive
        assert result.category == "api_key_or_token"

    def test_google_api_key_rejected(self) -> None:
        result = validate_sensitive_input("AIzaSyA1234567890abcdefghijklmnopqrstuv")
        assert result.is_sensitive
        assert result.category == "api_key_or_token"

    def test_credential_dump_format_rejected(self) -> None:
        result = validate_sensitive_input("user@example.com:SuperSecretPassword123!")
        assert result.is_sensitive
        assert result.category == "credential_dump"

    def test_password_parameter_rejected(self) -> None:
        result = validate_sensitive_input("password=MySecretPassword123")
        assert result.is_sensitive
        assert result.category == "password"

    def test_private_key_header_rejected(self) -> None:
        result = validate_sensitive_input("-----BEGIN PRIVATE KEY-----\nMIIEvgIBADANBg...")
        assert result.is_sensitive
        assert result.category == "private_key"

    def test_database_connection_string_rejected(self) -> None:
        result = validate_sensitive_input("postgres://user:secretpass@localhost:5432/mydb")
        assert result.is_sensitive
        assert result.category == "database_credentials"

    def test_session_cookie_rejected(self) -> None:
        result = validate_sensitive_input("PHPSESSID=1234567890abcdef1234567890abcdef")
        assert result.is_sensitive
        assert result.category == "session_cookie"

    def test_ssn_pattern_rejected(self) -> None:
        result = validate_sensitive_input("123-45-6789")
        assert result.is_sensitive
        assert result.category == "national_identity"

    def test_credit_card_pan_rejected(self) -> None:
        result = validate_sensitive_input("4532015112830366")
        assert result.is_sensitive
        assert result.category == "payment_card"

    def test_bulk_email_list_rejected(self) -> None:
        bulk = "user1@a.com, user2@b.com, user3@c.com, user4@d.com"
        result = validate_sensitive_input(bulk)
        assert result.is_sensitive
        assert result.category == "bulk_email_list"
        assert "bulk" in (result.reason or "").lower()

    def test_single_email_passes(self) -> None:
        result = validate_sensitive_input("user@example.com")
        assert not result.is_sensitive


class TestRedactSensitiveText:
    def test_redacts_stripe_key(self) -> None:
        raw = "Using key sk_live_51abcdefghijklmnopqrstuvwxyz123456789 for lookup"
        redacted = redact_sensitive_text(raw)
        assert "sk_live_" not in redacted
        assert "[REDACTED" in redacted

    def test_redacts_credential_dump(self) -> None:
        raw = "Found record user@domain.com:Password123 in list"
        redacted = redact_sensitive_text(raw)
        assert "Password123" not in redacted
        assert "[REDACTED_CREDENTIAL_DUMP]" in redacted

    def test_redacts_ssn(self) -> None:
        raw = "Target SSN is 123-45-6789"
        redacted = redact_sensitive_text(raw)
        assert "123-45-6789" not in redacted
        assert "[REDACTED_SSN]" in redacted

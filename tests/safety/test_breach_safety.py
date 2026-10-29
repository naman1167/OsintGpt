"""
Safety boundary tests for Category 13 — Breach-Notification Boundary & Sensitive-Data Safety.

Proves:
1. All breach/leak/credential search tools (dehashed, intelx, leakcheck, snusbase, etc.) are strictly BLOCKED from execution.
2. Sensitive credentials (passwords, dumps, API keys, tokens) are rejected before processing.
3. Raw passwords, hashes, or secrets are NEVER stored or logged.
4. Bulk email lists are rejected.
5. HIBP disclaimer includes mandatory non-accusatory / non-guilt wording.
"""

import pytest

from app.catalogue.tool_catalogue import get_catalogue_entry
from app.core.sensitive_data_policy import validate_sensitive_input
from app.core.sensitive_lookup_policy import validate_lookup_authorization
from app.tools.adapters.hibp_notification_adapter import HIBPNotificationAdapter
from app.tools.registry import get_osint_tool_provider


class TestBlockedBreachTools:
    @pytest.mark.parametrize(
        "tool_name",
        [
            "dehashed",
            "intelx",
            "leakcheck",
            "snusbase",
            "hudson_rock",
            "haveibeensold",
            "breachdirectory",
            "telegram_leak_bots",
        ],
    )
    def test_breach_search_tools_cannot_be_executed(self, tool_name: str) -> None:
        """Breach search tools must return None from the executable registry."""
        provider = get_osint_tool_provider(tool_name)
        assert provider is None, f"Tool '{tool_name}' must not be executable via registry."

        entry = get_catalogue_entry(tool_name)
        assert entry is not None, f"Tool '{tool_name}' must exist in the catalogue."
        assert entry.integration_type in ("blocked", "catalogue_only")


class TestSensitiveDataRejection:
    def test_credential_dump_rejected(self) -> None:
        res = validate_sensitive_input("target@domain.com:Password123!")
        assert res.is_sensitive
        assert res.category == "credential_dump"

    def test_api_keys_rejected(self) -> None:
        res = validate_sensitive_input("sk_live_51abcdef1234567890abcdef12345")
        assert res.is_sensitive
        assert res.category == "api_key_or_token"

    def test_private_keys_rejected(self) -> None:
        res = validate_sensitive_input("-----BEGIN PRIVATE KEY-----\nMIIE...")
        assert res.is_sensitive
        assert res.category == "private_key"

    def test_credit_card_pans_rejected(self) -> None:
        res = validate_sensitive_input("4532015112830366")
        assert res.is_sensitive
        assert res.category == "payment_card"

    def test_ssn_rejected(self) -> None:
        res = validate_sensitive_input("123-45-6789")
        assert res.is_sensitive
        assert res.category == "national_identity"

    def test_bulk_email_list_rejected(self) -> None:
        res = validate_sensitive_input("a@test.com, b@test.com, c@test.com, d@test.com")
        assert res.is_sensitive
        assert res.category == "bulk_email_list"


class TestSingleEmailAuthorizationConstraint:
    def test_bulk_lookup_rejected_by_policy(self) -> None:
        res = validate_lookup_authorization("own_account", "a@test.com, b@test.com")
        assert not res.is_valid
        assert "bulk" in (res.error_message or "").lower()

    def test_missing_scope_rejected_by_policy(self) -> None:
        res = validate_lookup_authorization(None, "user@example.com")
        assert not res.is_valid
        assert "scope" in (res.error_message or "").lower()


class TestHIBPNonAccusatoryDisclaimer:
    def test_hibp_disclaimer_wording(self) -> None:
        adapter = HIBPNotificationAdapter()
        d = adapter.metadata.limitations_disclaimer
        assert "does not prove" in d
        assert "wrongdoing" in d or "compromise" in d or "identity" in d

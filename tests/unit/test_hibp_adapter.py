"""Unit tests for HIBPNotificationAdapter — minimal metadata extraction, authorization scope, guards, and caching."""

from unittest.mock import MagicMock, patch

import pytest

from app.tools.adapters.hibp_notification_adapter import HIBPNotificationAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.fixture()
def adapter() -> HIBPNotificationAdapter:
    return HIBPNotificationAdapter()


def _make_settings(**kwargs: object) -> MagicMock:
    s = MagicMock()
    s.ENABLE_HIBP = kwargs.get("ENABLE_HIBP", False)
    s.HIBP_API_KEY = kwargs.get("HIBP_API_KEY", None)
    s.HIBP_API_URL = kwargs.get("HIBP_API_URL", "https://haveibeenpwned.com/api/v3")
    s.ENABLE_OPTIONAL_TOOLS = kwargs.get("ENABLE_OPTIONAL_TOOLS", False)
    s.OSINT_CACHE_TTL_SECONDS = kwargs.get("OSINT_CACHE_TTL_SECONDS", 86400)
    s.NOMINATIM_USER_AGENT = kwargs.get("NOMINATIM_USER_AGENT", "FraudTrace/1.0")
    return s


class TestHIBPGuards:
    @pytest.mark.asyncio
    async def test_disabled_by_default(self, adapter: HIBPNotificationAdapter) -> None:
        """HIBP must be disabled by default."""
        with patch("app.tools.adapters.hibp_notification_adapter.settings", _make_settings()):
            result = await adapter.execute(
                OSINTToolInput(input_type="email", value="user@example.com", user_confirmed=True)
            )
        assert result.status == "disabled"

    @pytest.mark.asyncio
    async def test_not_configured_if_missing_api_key(
        self, adapter: HIBPNotificationAdapter
    ) -> None:
        """ENABLE_HIBP=true but no key returns not_configured."""
        with patch(
            "app.tools.adapters.hibp_notification_adapter.settings",
            _make_settings(ENABLE_HIBP=True, HIBP_API_KEY=None),
        ):
            result = await adapter.execute(
                OSINTToolInput(input_type="email", value="user@example.com", user_confirmed=True)
            )
        assert result.status == "not_configured"

    @pytest.mark.asyncio
    async def test_confirmation_required(self, adapter: HIBPNotificationAdapter) -> None:
        """Requires user_confirmed=True."""
        with patch(
            "app.tools.adapters.hibp_notification_adapter.settings",
            _make_settings(ENABLE_HIBP=True, HIBP_API_KEY="test_key_123"),
        ):
            result = await adapter.execute(
                OSINTToolInput(input_type="email", value="user@example.com", user_confirmed=False)
            )
        assert result.status == "confirmation_required"

    @pytest.mark.asyncio
    async def test_sensitive_credential_dump_rejected(
        self, adapter: HIBPNotificationAdapter
    ) -> None:
        """Submitting a credential dump (email:pass) returns sensitive_data_rejected."""
        with patch(
            "app.tools.adapters.hibp_notification_adapter.settings",
            _make_settings(ENABLE_HIBP=True, HIBP_API_KEY="test_key_123"),
        ):
            result = await adapter.execute(
                OSINTToolInput(
                    input_type="email",
                    value="user@example.com:Password123!",
                    user_confirmed=True,
                )
            )
        assert result.status == "sensitive_data_rejected"
        assert "[REDACTED" in result.input_value


class TestHIBPExecution:
    @pytest.mark.asyncio
    async def test_cached_response_returns_minimal_data(
        self, adapter: HIBPNotificationAdapter
    ) -> None:
        """Cache hit returns minimal breach metadata only."""
        fake_cached = {
            "email_hash": "a" * 64,
            "breaches": [
                {"Name": "Adobe"},
                {"Name": "LinkedIn"},
            ],
        }

        with (
            patch(
                "app.tools.adapters.hibp_notification_adapter.settings",
                _make_settings(ENABLE_HIBP=True, HIBP_API_KEY="test_key_123"),
            ),
            patch(
                "app.tools.adapters.hibp_notification_adapter.get_osint_cached_response",
                return_value=fake_cached,
            ),
        ):
            result = await adapter.execute(
                OSINTToolInput(
                    input_type="email",
                    value="user@example.com",
                    user_confirmed=True,
                    authorization_scope="own_account",
                )
            )

        assert result.status == "success"
        assert result.cached is True
        assert len(result.evidence_items) == 1
        ev = result.evidence_items[0]
        assert ev.normalized_fields.get("breach_count") == 2
        assert "Adobe" in ev.normalized_fields.get("breach_names", [])

        # Verify no raw password or secret data exists in raw_data
        raw = ev.raw_data
        assert "password" not in raw
        assert "hash_dump" not in raw
        assert "records" not in raw

    @pytest.mark.asyncio
    async def test_disclaimer_presents_non_accusatory_wording(
        self, adapter: HIBPNotificationAdapter
    ) -> None:
        """Disclaimer must state that exposure does not prove compromise or wrongdoing."""
        d = adapter.metadata.limitations_disclaimer.lower()
        assert "does not prove" in d
        assert "wrongdoing" in d or "compromise" in d

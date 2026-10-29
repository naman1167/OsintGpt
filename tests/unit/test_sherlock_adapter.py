"""Unit tests for SherlockAdapter — subprocess execution, guards, and fallback checks."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.tools.adapters.sherlock_adapter import SherlockAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.fixture()
def adapter() -> SherlockAdapter:
    return SherlockAdapter()


def _make_settings(**kwargs: object) -> MagicMock:
    s = MagicMock()
    s.ENABLE_SHERLOCK = kwargs.get("ENABLE_SHERLOCK", False)
    s.SHERLOCK_TIMEOUT_SECONDS = kwargs.get("SHERLOCK_TIMEOUT_SECONDS", 20.0)
    s.SHERLOCK_MAX_SITES_PER_RUN = kwargs.get("SHERLOCK_MAX_SITES_PER_RUN", 5)
    s.ENABLE_OPTIONAL_TOOLS = kwargs.get("ENABLE_OPTIONAL_TOOLS", False)
    s.OSINT_CACHE_TTL_SECONDS = kwargs.get("OSINT_CACHE_TTL_SECONDS", 86400)
    return s


class TestSherlockGuards:
    @pytest.mark.asyncio
    async def test_disabled_by_default(self, adapter: SherlockAdapter) -> None:
        """Sherlock must be disabled by default."""
        with patch("app.tools.adapters.sherlock_adapter.settings", _make_settings()):
            result = await adapter.execute(
                OSINTToolInput(input_type="username", value="johndoe", user_confirmed=True)
            )
        assert result.status == "disabled"
        assert "ENABLE_SHERLOCK" in (result.error_message or "")

    @pytest.mark.asyncio
    async def test_confirmation_required(self, adapter: SherlockAdapter) -> None:
        """Sherlock requires user_confirmed=True before execution."""
        with patch(
            "app.tools.adapters.sherlock_adapter.settings",
            _make_settings(ENABLE_SHERLOCK=True),
        ):
            result = await adapter.execute(
                OSINTToolInput(input_type="username", value="johndoe", user_confirmed=False)
            )
        assert result.status == "confirmation_required"

    @pytest.mark.asyncio
    async def test_empty_username(self, adapter: SherlockAdapter) -> None:
        """Empty username returns invalid_input."""
        with patch(
            "app.tools.adapters.sherlock_adapter.settings",
            _make_settings(ENABLE_SHERLOCK=True),
        ):
            result = await adapter.execute(
                OSINTToolInput(input_type="username", value="   ", user_confirmed=True)
            )
        assert result.status == "invalid_input"


class TestSherlockExecution:
    @pytest.mark.asyncio
    async def test_cached_response_returns_success(self, adapter: SherlockAdapter) -> None:
        """Cache hit skips execution and returns evidence."""
        fake_cached = {
            "username": "johndoe",
            "matches": [
                {
                    "platform": "GitHub",
                    "canonical_username": "johndoe",
                    "profile_url": "https://github.com/johndoe",
                    "status": "found",
                    "status_code": 200,
                    "title": "GitHub Profile: @johndoe",
                }
            ],
        }

        with (
            patch(
                "app.tools.adapters.sherlock_adapter.settings",
                _make_settings(ENABLE_SHERLOCK=True),
            ),
            patch(
                "app.tools.adapters.sherlock_adapter.get_osint_cached_response",
                return_value=fake_cached,
            ),
        ):
            result = await adapter.execute(
                OSINTToolInput(input_type="username", value="johndoe", user_confirmed=True)
            )

        assert result.status == "success"
        assert result.cached is True
        assert len(result.evidence_items) == 1
        assert result.evidence_items[0].normalized_fields.get("platform") == "GitHub"

    @pytest.mark.asyncio
    async def test_fallback_allowlist_checks_found(self, adapter: SherlockAdapter) -> None:
        """Fallback allowlist check processes HTTP 200 as found."""
        import httpx

        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200

        with (
            patch(
                "app.tools.adapters.sherlock_adapter.settings",
                _make_settings(ENABLE_SHERLOCK=True),
            ),
            patch(
                "app.tools.adapters.sherlock_adapter.get_osint_cached_response",
                return_value=None,
            ),
            patch(
                "app.tools.adapters.sherlock_adapter.SherlockAdapter._run_sherlock_cli_subprocess",
                new_callable=AsyncMock,
                return_value=None,
            ),
            patch("httpx.AsyncClient") as mock_client,
        ):
            mock_ctx = AsyncMock()
            mock_ctx.get = AsyncMock(return_value=mock_resp)
            mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            mock_client.return_value.__aexit__ = AsyncMock(return_value=None)

            result = await adapter.execute(
                OSINTToolInput(input_type="username", value="johndoe", user_confirmed=True)
            )

        assert result.status == "success"
        assert len(result.evidence_items) > 0

    @pytest.mark.asyncio
    async def test_blocked_and_error_statuses_are_distinct(self, adapter: SherlockAdapter) -> None:
        """Blocked HTTP status 403 returns blocked status, not not_found."""
        import httpx

        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 403

        with (
            patch(
                "app.tools.adapters.sherlock_adapter.settings",
                _make_settings(ENABLE_SHERLOCK=True),
            ),
            patch(
                "app.tools.adapters.sherlock_adapter.get_osint_cached_response",
                return_value=None,
            ),
            patch(
                "app.tools.adapters.sherlock_adapter.SherlockAdapter._run_sherlock_cli_subprocess",
                new_callable=AsyncMock,
                return_value=None,
            ),
            patch("httpx.AsyncClient") as mock_client,
        ):
            mock_ctx = AsyncMock()
            mock_ctx.get = AsyncMock(return_value=mock_resp)
            mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            mock_client.return_value.__aexit__ = AsyncMock(return_value=None)

            result = await adapter.execute(
                OSINTToolInput(input_type="username", value="johndoe", user_confirmed=True)
            )

        assert result.status == "blocked"

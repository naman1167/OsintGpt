"""Unit tests for NominatimAdapter — forward/reverse geocoding with all guards."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.tools.adapters.nominatim_adapter import NominatimAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.fixture()
def adapter() -> NominatimAdapter:
    return NominatimAdapter()


def _make_settings(**kwargs: object) -> MagicMock:
    s = MagicMock()
    s.ENABLE_NOMINATIM = kwargs.get("ENABLE_NOMINATIM", False)
    s.NOMINATIM_BASE_URL = kwargs.get("NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org")
    s.NOMINATIM_USER_AGENT = kwargs.get("NOMINATIM_USER_AGENT", "FraudTrace/1.0 (osint-research)")
    s.NOMINATIM_TIMEOUT_SECONDS = kwargs.get("NOMINATIM_TIMEOUT_SECONDS", 10.0)
    s.NOMINATIM_CACHE_TTL = kwargs.get("NOMINATIM_CACHE_TTL", 86400)
    s.ENABLE_OPTIONAL_TOOLS = kwargs.get("ENABLE_OPTIONAL_TOOLS", False)
    return s


class TestNominatimGuards:
    @pytest.mark.asyncio
    async def test_disabled_by_default(self, adapter: NominatimAdapter) -> None:
        """Nominatim must be disabled by default (ENABLE_NOMINATIM=false)."""
        with patch("app.tools.adapters.nominatim_adapter.settings", _make_settings()):
            result = await adapter.execute(
                OSINTToolInput(input_type="place_name", value="London", user_confirmed=True)
            )
        assert result.status == "disabled"
        assert "ENABLE_NOMINATIM" in (result.error_message or "")

    @pytest.mark.asyncio
    async def test_confirmation_required(self, adapter: NominatimAdapter) -> None:
        """Nominatim requires user_confirmed=True before any network call."""
        with patch(
            "app.tools.adapters.nominatim_adapter.settings",
            _make_settings(ENABLE_NOMINATIM=True),
        ):
            result = await adapter.execute(
                OSINTToolInput(input_type="place_name", value="London", user_confirmed=False)
            )
        assert result.status == "confirmation_required"

    @pytest.mark.asyncio
    async def test_invalid_coordinates(self, adapter: NominatimAdapter) -> None:
        """Malformed coordinate string returns invalid_input."""
        with patch(
            "app.tools.adapters.nominatim_adapter.settings",
            _make_settings(ENABLE_NOMINATIM=True),
        ):
            result = await adapter.execute(
                OSINTToolInput(
                    input_type="coordinates",
                    value="not_a_coordinate",
                    user_confirmed=True,
                )
            )
        assert result.status == "invalid_input"


class TestNominatimCacheHit:
    @pytest.mark.asyncio
    async def test_cache_hit_skips_network(self, adapter: NominatimAdapter) -> None:
        """A cache hit must return success without making any network calls."""
        fake_cached: dict[str, object] = {
            "result": {
                "lat": "51.5074",
                "lon": "-0.1278",
                "display_name": "London, England",
                "address": {"country": "United Kingdom", "country_code": "gb", "city": "London"},
                "osm_id": 123456,
            },
            "query": "London",
            "type": "forward",
        }
        with (
            patch(
                "app.tools.adapters.nominatim_adapter.settings",
                _make_settings(ENABLE_NOMINATIM=True),
            ),
            patch(
                "app.tools.adapters.nominatim_adapter.get_osint_cached_response",
                return_value=fake_cached,
            ),
        ):
            result = await adapter.execute(
                OSINTToolInput(input_type="place_name", value="London", user_confirmed=True)
            )
        assert result.status == "success"
        assert result.cached is True
        assert result.evidence_items
        nf = result.evidence_items[0].normalized_fields
        assert nf.get("country") == "United Kingdom"
        assert nf.get("city") == "London"

    @pytest.mark.asyncio
    async def test_reverse_cache_hit(self, adapter: NominatimAdapter) -> None:
        """Reverse geocoding also returns success from cache."""
        fake_cached: dict[str, object] = {
            "result": {
                "lat": "51.5074",
                "lon": "-0.1278",
                "display_name": "Westminster, London",
                "address": {"country": "United Kingdom", "country_code": "gb"},
                "osm_id": 654321,
            },
            "query": "51.5074, -0.1278",
            "type": "reverse",
        }
        with (
            patch(
                "app.tools.adapters.nominatim_adapter.settings",
                _make_settings(ENABLE_NOMINATIM=True),
            ),
            patch(
                "app.tools.adapters.nominatim_adapter.get_osint_cached_response",
                return_value=fake_cached,
            ),
        ):
            result = await adapter.execute(
                OSINTToolInput(
                    input_type="coordinates",
                    value="51.5074, -0.1278",
                    user_confirmed=True,
                )
            )
        assert result.status == "success"
        assert result.cached is True


class TestNominatimNetworkErrors:
    @pytest.mark.asyncio
    async def test_timeout_returns_timeout_status(self, adapter: NominatimAdapter) -> None:
        """httpx.TimeoutException → status='timeout'."""
        import httpx

        with (
            patch(
                "app.tools.adapters.nominatim_adapter.settings",
                _make_settings(ENABLE_NOMINATIM=True),
            ),
            patch(
                "app.tools.adapters.nominatim_adapter.get_osint_cached_response",
                return_value=None,
            ),
            patch(
                "app.tools.adapters.nominatim_adapter._throttle_nominatim",
                new_callable=AsyncMock,
            ),
            patch("httpx.AsyncClient") as mock_client,
        ):
            mock_ctx = AsyncMock()
            mock_ctx.get = AsyncMock(side_effect=httpx.TimeoutException("timeout"))
            mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            mock_client.return_value.__aexit__ = AsyncMock(return_value=None)

            result = await adapter.execute(
                OSINTToolInput(input_type="place_name", value="London", user_confirmed=True)
            )
        assert result.status == "timeout"

    @pytest.mark.asyncio
    async def test_rate_limit_response(self, adapter: NominatimAdapter) -> None:
        """HTTP 429 → status='rate_limited'."""
        import httpx

        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 429

        with (
            patch(
                "app.tools.adapters.nominatim_adapter.settings",
                _make_settings(ENABLE_NOMINATIM=True),
            ),
            patch(
                "app.tools.adapters.nominatim_adapter.get_osint_cached_response",
                return_value=None,
            ),
            patch(
                "app.tools.adapters.nominatim_adapter._throttle_nominatim",
                new_callable=AsyncMock,
            ),
            patch("httpx.AsyncClient") as mock_client,
        ):
            mock_ctx = AsyncMock()
            mock_ctx.get = AsyncMock(return_value=mock_response)
            mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            mock_client.return_value.__aexit__ = AsyncMock(return_value=None)

            result = await adapter.execute(
                OSINTToolInput(input_type="place_name", value="London", user_confirmed=True)
            )
        assert result.status == "rate_limited"

    @pytest.mark.asyncio
    async def test_empty_results_returns_not_checked(self, adapter: NominatimAdapter) -> None:
        """Empty array response → status='not_checked'."""
        import httpx

        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = []

        with (
            patch(
                "app.tools.adapters.nominatim_adapter.settings",
                _make_settings(ENABLE_NOMINATIM=True),
            ),
            patch(
                "app.tools.adapters.nominatim_adapter.get_osint_cached_response",
                return_value=None,
            ),
            patch(
                "app.tools.adapters.nominatim_adapter._throttle_nominatim",
                new_callable=AsyncMock,
            ),
            patch("httpx.AsyncClient") as mock_client,
        ):
            mock_ctx = AsyncMock()
            mock_ctx.get = AsyncMock(return_value=mock_response)
            mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            mock_client.return_value.__aexit__ = AsyncMock(return_value=None)

            result = await adapter.execute(
                OSINTToolInput(
                    input_type="place_name", value="nonexistentplace123", user_confirmed=True
                )
            )
        assert result.status == "not_checked"


class TestNominatimUserAgent:
    def test_metadata_has_custom_user_agent_note(self, adapter: NominatimAdapter) -> None:
        """Metadata privacy_notes must mention User-Agent."""
        assert (
            "User-Agent" in adapter.metadata.privacy_notes
            or "FraudTrace" in adapter.metadata.privacy_notes
        )

    def test_metadata_terms_url_points_to_osm_policy(self, adapter: NominatimAdapter) -> None:
        """Terms URL must point to the Nominatim usage policy."""
        assert "osmfoundation.org" in adapter.metadata.terms_url

    @pytest.mark.asyncio
    async def test_health_check_reflects_disabled_state(self, adapter: NominatimAdapter) -> None:
        """health_check returns False when ENABLE_NOMINATIM=false."""
        with patch("app.tools.adapters.nominatim_adapter.settings", _make_settings()):
            assert not await adapter.health_check()


class TestNominatimDisclaimer:
    def test_osm_attribution_in_disclaimer(self, adapter: NominatimAdapter) -> None:
        """Disclaimer must include OpenStreetMap attribution."""
        d = adapter.metadata.limitations_disclaimer
        assert "openstreetmap" in d.lower()

    def test_no_person_location_claim_in_disclaimer(self, adapter: NominatimAdapter) -> None:
        """Disclaimer must state that results do not reveal home address or current whereabouts."""
        d = adapter.metadata.limitations_disclaimer.lower()
        assert "current" in d or "home address" in d or "live" in d or "movement" in d

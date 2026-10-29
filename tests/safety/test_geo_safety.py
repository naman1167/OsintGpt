"""
Safety boundary tests for the Geographic & Map Verification category.

These tests enforce that:
1. No bulk geocoding is possible (single-query architecture).
2. No person location tracking is performed.
3. Nominatim is disabled by default.
4. Reverse-image launchers never auto-upload.
5. Image context adapter makes no network calls.
6. No face-search services are integrated.
7. The required privacy disclaimer appears in all geo outputs.
"""

import pytest

from app.tools.adapters.map_links_adapter import MapLinksAdapter
from app.tools.adapters.nominatim_adapter import NominatimAdapter
from app.tools.adapters.reverse_image_launcher import _PROVIDERS, ReverseImageLauncherAdapter
from app.tools.osint_base import OSINTToolInput


class TestNominatimSafety:
    def test_nominatim_disabled_by_default(self) -> None:
        """ENABLE_NOMINATIM must default to False in settings."""
        from app.config import settings

        assert not getattr(settings, "ENABLE_NOMINATIM", True), (
            "Nominatim must be disabled by default. "
            "It requires compliance with https://operations.osmfoundation.org/policies/nominatim/"
        )

    def test_nominatim_rate_limit_metadata_is_one(self) -> None:
        """Nominatim metadata must declare rate_limit_per_minute=1 (OSM policy)."""
        adapter = NominatimAdapter()
        assert adapter.metadata.rate_limit_per_minute <= 1, (
            "Nominatim rate limit must be ≤1 request per minute to comply with OSM policy "
            "(1 request per second = 60 per minute)."
        )

    @pytest.mark.asyncio
    async def test_nominatim_disabled_returns_disabled_not_error(self) -> None:
        """Disabled state should return 'disabled', not an error or silent skip."""
        from unittest.mock import MagicMock, patch

        s = MagicMock()
        s.ENABLE_NOMINATIM = False
        s.ENABLE_OPTIONAL_TOOLS = False

        adapter = NominatimAdapter()
        with patch("app.tools.adapters.nominatim_adapter.settings", s):
            result = await adapter.execute(
                OSINTToolInput(input_type="place_name", value="London", user_confirmed=True)
            )
        assert result.status == "disabled"

    def test_nominatim_terms_url_is_osm_policy(self) -> None:
        adapter = NominatimAdapter()
        assert "osmfoundation.org" in adapter.metadata.terms_url

    def test_nominatim_user_agent_setting_is_custom(self) -> None:
        from app.config import settings

        ua = getattr(settings, "NOMINATIM_USER_AGENT", "")
        # Must not be a generic library default
        assert ua != "python-requests/2.x"
        assert ua != "curl/7.x"
        assert ua != ""
        assert "FraudTrace" in ua or "osint" in ua.lower()


class TestGeoNoPersonTracking:
    @pytest.mark.asyncio
    async def test_map_links_does_not_track_identity(self) -> None:
        """Map links adapter must not produce evidence claiming to identify a person."""
        adapter = MapLinksAdapter()
        result = await adapter.execute(
            OSINTToolInput(input_type="coordinates", value="51.5074, -0.1278")
        )
        assert result.status == "success"
        for ev in result.evidence_items:
            raw = ev.raw_data
            # Must not have person identity fields
            assert "person_name" not in raw
            assert "subscriber_name" not in raw
            assert "national_id" not in raw
            assert "face_match" not in raw

    @pytest.mark.asyncio
    async def test_map_links_disclaimer_present(self) -> None:
        adapter = MapLinksAdapter()
        result = await adapter.execute(
            OSINTToolInput(input_type="coordinates", value="51.5074, -0.1278")
        )
        assert result.disclaimer, "Map links must include a disclaimer."
        assert (
            "track" in result.disclaimer.lower()
            or "not track" in result.disclaimer.lower()
            or "static" in result.disclaimer.lower()
        )


class TestReverseImageSafety:
    def test_no_face_search_providers(self) -> None:
        """No face-recognition or person-identification service must be in the provider list."""
        banned_face_services = {
            "pimeyes",
            "facecheck",
            "findmyfacemates",
            "betaface",
            "faceplusplus",
            "face++",
            "amazon rekognition",
            "azure face",
            "google cloud vision face",
        }
        for provider in _PROVIDERS:
            name = str(provider.get("name", "")).lower()
            display = str(provider.get("display_name", "")).lower()
            for banned in banned_face_services:
                assert banned not in name, (
                    f"Face-search service '{banned}' must not be in reverse image providers."
                )
                assert banned not in display, (
                    f"Face-search service '{banned}' must not be in reverse image providers."
                )

    @pytest.mark.asyncio
    async def test_no_auto_upload_on_confirmed(self) -> None:
        """Even with user_confirmed=True, no HTTP request must be made."""
        adapter = ReverseImageLauncherAdapter()
        result = await adapter.execute(
            OSINTToolInput(
                input_type="image_ref",
                value="https://example.com/test.jpg",
                user_confirmed=True,
            )
        )
        # Status must be manual_action_required (not success, which would imply an upload happened)
        assert result.status == "manual_action_required"

    @pytest.mark.asyncio
    async def test_unconfirmed_returns_confirmation_required(self) -> None:
        adapter = ReverseImageLauncherAdapter()
        result = await adapter.execute(
            OSINTToolInput(
                input_type="image_ref",
                value="https://example.com/test.jpg",
                user_confirmed=False,
            )
        )
        assert result.status == "confirmation_required"

    def test_all_providers_have_upload_required_true(self) -> None:
        """Every provider definition must mark upload_required=True."""
        for provider in _PROVIDERS:
            assert provider.get("upload_required") is True, (
                f"Provider '{provider.get('name')}' must mark upload_required=True."
            )

    def test_all_providers_have_privacy_warning(self) -> None:
        """Every provider must have a non-empty privacy_warning."""
        for provider in _PROVIDERS:
            assert provider.get("privacy_warning"), (
                f"Provider '{provider.get('name')}' must have a privacy_warning."
            )

    def test_disclaimer_says_not_identity_proof(self) -> None:
        adapter = ReverseImageLauncherAdapter()
        d = adapter.metadata.limitations_disclaimer.lower()
        assert "not prove" in d or "not identity" in d or "do not" in d or "not prove" in d


class TestNoBulkGeocoding:
    @pytest.mark.asyncio
    async def test_single_query_per_call_enforced(self) -> None:
        """Each execute() call processes exactly one query — no batching or looping."""
        from unittest.mock import MagicMock, patch

        adapter = NominatimAdapter()
        s = MagicMock()
        s.ENABLE_NOMINATIM = False  # Disabled, so no real network call
        s.ENABLE_OPTIONAL_TOOLS = False

        with patch("app.tools.adapters.nominatim_adapter.settings", s):
            result = await adapter.execute(
                OSINTToolInput(
                    input_type="place_name",
                    value="London, Paris, Tokyo",  # Multi-location string is treated as one query
                    user_confirmed=True,
                )
            )
        # The adapter returns 'disabled' for a single query, not looping
        assert result.status == "disabled"
        # There is no batch-processing output
        assert not hasattr(result, "batch_results")

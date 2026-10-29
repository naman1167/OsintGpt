"""Unit tests for MapLinksAdapter — 100% local, no network calls."""

import pytest

from app.tools.adapters.map_links_adapter import (
    MapLinksAdapter,
    generate_map_links,
)
from app.tools.osint_base import OSINTToolInput


@pytest.fixture()
def adapter() -> MapLinksAdapter:
    return MapLinksAdapter()


class TestGenerateMapLinks:
    def test_coord_generates_all_three_links(self) -> None:
        links = generate_map_links(51.5074, -0.1278, None)
        assert links.openstreetmap_url is not None
        assert links.google_maps_url is not None
        assert links.bing_maps_url is not None

    def test_osm_url_contains_lat_lon(self) -> None:
        links = generate_map_links(51.5074, -0.1278, None)
        assert "51.5074" in (links.openstreetmap_url or "")
        assert "-0.1278" in (links.openstreetmap_url or "")

    def test_google_maps_url_contains_lat_lon(self) -> None:
        links = generate_map_links(51.5074, -0.1278, None)
        assert "51.5074" in (links.google_maps_url or "")
        assert "-0.1278" in (links.google_maps_url or "")

    def test_bing_maps_url_contains_lat_lon(self) -> None:
        links = generate_map_links(51.5074, -0.1278, None)
        assert "51.5074" in (links.bing_maps_url or "")

    def test_place_name_generates_search_links(self) -> None:
        links = generate_map_links(None, None, "Eiffel Tower")
        assert links.openstreetmap_url is not None
        assert "Eiffel" in (links.openstreetmap_url or "") or "Eiffel" in (
            links.google_maps_url or ""
        )

    def test_place_name_no_bing_link(self) -> None:
        links = generate_map_links(None, None, "Eiffel Tower")
        assert links.bing_maps_url is None

    def test_no_data_returns_empty_links(self) -> None:
        links = generate_map_links(None, None, None)
        assert links.openstreetmap_url is None

    def test_custom_zoom(self) -> None:
        links = generate_map_links(51.5074, -0.1278, None, zoom=10)
        assert "10" in (links.openstreetmap_url or "")


class TestMapLinksAdapter:
    @pytest.mark.asyncio
    async def test_coordinate_input_success(self, adapter: MapLinksAdapter) -> None:
        result = await adapter.execute(
            OSINTToolInput(input_type="coordinates", value="51.5074, -0.1278")
        )
        assert result.status == "success"
        assert result.evidence_items
        nf = result.evidence_items[0].normalized_fields
        assert nf.get("openstreetmap_url") is not None

    @pytest.mark.asyncio
    async def test_place_name_input_success(self, adapter: MapLinksAdapter) -> None:
        result = await adapter.execute(
            OSINTToolInput(input_type="place_name", value="Eiffel Tower, Paris")
        )
        assert result.status == "success"
        assert result.evidence_items

    @pytest.mark.asyncio
    async def test_invalid_coordinates_error(self, adapter: MapLinksAdapter) -> None:
        result = await adapter.execute(OSINTToolInput(input_type="coordinates", value="not_coords"))
        assert result.status == "invalid_input"

    @pytest.mark.asyncio
    async def test_out_of_bounds_coordinates(self, adapter: MapLinksAdapter) -> None:
        result = await adapter.execute(
            OSINTToolInput(input_type="coordinates", value="200.0, 300.0")
        )
        assert result.status == "invalid_input"

    @pytest.mark.asyncio
    async def test_no_confirmation_needed(self, adapter: MapLinksAdapter) -> None:
        """Map links adapter is local — no confirmation required."""
        result = await adapter.execute(
            OSINTToolInput(input_type="coordinates", value="51.5074, -0.1278", user_confirmed=False)
        )
        assert result.status == "success"

    @pytest.mark.asyncio
    async def test_health_check(self, adapter: MapLinksAdapter) -> None:
        assert await adapter.health_check() is True

    def test_risk_level_is_low(self, adapter: MapLinksAdapter) -> None:
        assert adapter.metadata.risk_level == "low"

    def test_no_api_keys_required(self, adapter: MapLinksAdapter) -> None:
        assert adapter.metadata.required_api_keys == []

    def test_disclaimer_mentions_no_tracking(self, adapter: MapLinksAdapter) -> None:
        d = adapter.metadata.limitations_disclaimer.lower()
        assert "track" in d or "tracking" in d or "not track" in d

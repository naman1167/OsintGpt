"""
Map Links Adapter — generates static map view URLs from user-supplied coordinates.

100% local processing. Zero network requests. Zero person tracking.
Returns manual links for investigator to open in a browser.
"""

import urllib.parse
from typing import Literal

from app.tools.adapters.geo_base import GeoVerificationResult, MapLinkSet
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

_DISCLAIMER = (
    "Map links are generated from user-supplied coordinates. "
    "They provide a static geographic view and do not track individuals, "
    "reveal live location, or prove that a person is or was at a location."
)


def _build_osm_url(lat: float, lon: float, zoom: int = 15) -> str:
    return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map={zoom}/{lat}/{lon}"


def _build_google_maps_url(lat: float, lon: float, zoom: int = 15) -> str:
    return f"https://www.google.com/maps?q={lat},{lon}&z={zoom}"


def _build_bing_maps_url(lat: float, lon: float, zoom: int = 15) -> str:
    return f"https://www.bing.com/maps?cp={lat}~{lon}&lvl={zoom}"


def _build_osm_url_from_name(place_name: str) -> str:
    q = urllib.parse.quote_plus(place_name)
    return f"https://www.openstreetmap.org/search?query={q}"


def _build_google_maps_url_from_name(place_name: str) -> str:
    q = urllib.parse.quote_plus(place_name)
    return f"https://www.google.com/maps/search/{q}"


def generate_map_links(
    lat: float | None, lon: float | None, place_name: str | None, zoom: int = 15
) -> MapLinkSet:
    """
    Generates static map links from coordinates or place name.
    Returns a MapLinkSet with OSM, Google Maps, and Bing Maps URLs.
    """
    if lat is not None and lon is not None:
        return MapLinkSet(
            latitude=lat,
            longitude=lon,
            place_label=place_name,
            zoom_level=zoom,
            openstreetmap_url=_build_osm_url(lat, lon, zoom),
            google_maps_url=_build_google_maps_url(lat, lon, zoom),
            bing_maps_url=_build_bing_maps_url(lat, lon, zoom),
        )
    elif place_name:
        return MapLinkSet(
            latitude=None,
            longitude=None,
            place_label=place_name,
            zoom_level=zoom,
            openstreetmap_url=_build_osm_url_from_name(place_name),
            google_maps_url=_build_google_maps_url_from_name(place_name),
            bing_maps_url=None,
        )
    else:
        return MapLinkSet(disclaimer=_DISCLAIMER)


class MapLinksAdapter(OSINTToolProvider):
    """
    Generates static map view links (OSM, Google Maps, Bing Maps) from
    user-supplied coordinates or place name. Zero network requests.
    """

    metadata = OSINTToolMetadata(
        name="map_links",
        display_name="Static Map Links Generator (OSM / Google / Bing)",
        description=(
            "Generates static geographic map view links from user-supplied coordinates or "
            "place names. 100% local — no network requests, no person tracking."
        ),
        supported_inputs=["coordinates", "place_name", "location"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=1000,
        default_cache_ttl=0,
        terms_url="https://www.openstreetmap.org/copyright",
        privacy_notes="No data is transmitted externally. Links are generated locally.",
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        lat: float | None = None
        lon: float | None = None
        place_name: str | None = None

        if tool_input.input_type == "coordinates":
            from app.core.geo_validation import parse_coordinate_string, validate_coordinates

            parsed = parse_coordinate_string(raw_val)
            if parsed is None:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="invalid_input",
                    input_type=tool_input.input_type,
                    input_value=raw_val,
                    error_message=f"Cannot parse '{raw_val}' as coordinates. Expected 'lat, lon'.",
                    disclaimer=_DISCLAIMER,
                )
            lat, lon = parsed
            coord_val = validate_coordinates(lat, lon)
            if not coord_val.is_valid:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="invalid_input",
                    input_type=tool_input.input_type,
                    input_value=raw_val,
                    error_message=coord_val.error_reason or "Invalid coordinates.",
                    disclaimer=_DISCLAIMER,
                )
        else:
            place_name = raw_val

        map_links = generate_map_links(lat, lon, place_name)

        raw_it = tool_input.input_type
        input_type_val: Literal["place_name", "coordinates", "geojson", "unknown"] = (
            raw_it if raw_it in ("place_name", "coordinates", "geojson") else "unknown"  # type: ignore[assignment]
        )
        geo_result = GeoVerificationResult(
            original_input=raw_val,
            input_type=input_type_val,
            latitude=lat,
            longitude=lon,
            precision="unknown",
            place_label=place_name,
            source="local",
            provider=self.metadata.name,
            confidence="unknown",
            limitations=[_DISCLAIMER],
            status="success",
        )

        snippet = f"OSM: {map_links.openstreetmap_url} | Google Maps: {map_links.google_maps_url}"

        ev = OSINTEvidenceData(
            source_url=map_links.openstreetmap_url or "",
            source_domain="openstreetmap.org",
            source_type="map_links",
            title=f"Map Links: {raw_val[:80]}",
            snippet_or_excerpt=snippet,
            raw_data={
                "geo_result": geo_result.model_dump(),
                "map_links": map_links.model_dump(),
            },
            normalized_fields={
                "latitude": lat,
                "longitude": lon,
                "place_label": place_name,
                "openstreetmap_url": map_links.openstreetmap_url,
                "google_maps_url": map_links.google_maps_url,
                "bing_maps_url": map_links.bing_maps_url,
            },
            confidence="unknown",
            limitations=[_DISCLAIMER],
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="success",
            input_type=tool_input.input_type,
            input_value=raw_val,
            evidence_items=[ev],
            cached=False,
            disclaimer=_DISCLAIMER,
        )

"""
Nominatim Geocoding Adapter (Forward & Reverse).

Uses the official OpenStreetMap Nominatim API for forward (place → coordinates)
and reverse (coordinates → place) geocoding.

Policy compliance:
- User-Agent header: "FraudTrace/1.0 (osint-research)" identifies the application.
- Rate limit: ≤1 request per second to the public instance.
- Cache: All results cached with configurable TTL (default 24 h).
- Disabled by default: Requires ENABLE_NOMINATIM=true in settings.
- Confirmation gate: Requires user_confirmed=True before any network call.
- No bulk geocoding: Single-query-per-call architecture.
- Self-hosted support: NOMINATIM_BASE_URL can point to a private instance.
- Attribution: All results include © OpenStreetMap contributors notice.
- No person tracking: No repeated queries for the same person's movement.

Terms: https://operations.osmfoundation.org/policies/nominatim/
License: ODbL (Open Database Licence) for result data.
"""

import asyncio
import datetime
import hashlib
from typing import Any, Literal

import httpx

from app.config import settings
from app.tools.adapters.cache import (
    get_osint_cached_response,
    log_osint_usage,
    set_osint_cached_response,
)
from app.tools.adapters.geo_base import GeoVerificationResult
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

_OSM_ATTRIBUTION = "© OpenStreetMap contributors (ODbL). https://www.openstreetmap.org/copyright"

_LIMITATIONS = [
    "Geocoding results represent approximate public database records, not live or precise location data.",
    "Results do not reveal current whereabouts, home address, or movement history of any individual.",
    "Public Nominatim data accuracy varies by region. Always cross-reference with authoritative sources.",
    _OSM_ATTRIBUTION,
]

# Rate limiting: 1 req/s maximum for the public Nominatim instance
_RATE_LIMIT_LOCK = asyncio.Lock()
_LAST_REQUEST_TIME: float = 0.0


async def _throttle_nominatim() -> None:
    """Enforces ≤1 request per second for the public Nominatim instance."""
    global _LAST_REQUEST_TIME
    async with _RATE_LIMIT_LOCK:
        now = asyncio.get_event_loop().time()
        elapsed = now - _LAST_REQUEST_TIME
        if elapsed < 1.0:
            await asyncio.sleep(1.0 - elapsed)
        _LAST_REQUEST_TIME = asyncio.get_event_loop().time()


def _cache_key(prefix: str, query: str) -> str:
    h = hashlib.sha256(query.encode()).hexdigest()[:16]
    return f"nominatim:{prefix}:{h}"


class NominatimAdapter(OSINTToolProvider):
    """
    Forward and reverse geocoding via OpenStreetMap Nominatim.

    Forward geocoding: place name or address string → coordinates + place metadata.
    Reverse geocoding: lat/lon coordinates → place metadata.

    Disabled by default (ENABLE_NOMINATIM=false). Requires user confirmation.
    """

    metadata = OSINTToolMetadata(
        name="nominatim",
        display_name="OpenStreetMap Nominatim Geocoding",
        description=(
            "Forward and reverse geocoding using the official OpenStreetMap Nominatim API. "
            "Returns approximate public geographic metadata for user-supplied place names or coordinates."
        ),
        supported_inputs=["place_name", "coordinates", "location"],
        risk_level="medium",
        required_api_keys=[],
        rate_limit_per_minute=1,  # OSM policy: max 1 req/s
        default_cache_ttl=86400,
        terms_url="https://operations.osmfoundation.org/policies/nominatim/",
        privacy_notes=(
            "Queries are sent to the public Nominatim instance with a FraudTrace User-Agent. "
            "Only the user-supplied query string is transmitted. No personal identity, case ID, "
            "or investigator information is sent. Results are cached locally."
        ),
        limitations_disclaimer="\n".join(_LIMITATIONS),
    )

    async def health_check(self) -> bool:
        return bool(getattr(settings, "ENABLE_NOMINATIM", False))

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        # 1. Enabled guard
        if not getattr(settings, "ENABLE_NOMINATIM", False):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="disabled",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message=(
                    "Nominatim geocoding is disabled. Set ENABLE_NOMINATIM=true and "
                    "ensure your usage complies with https://operations.osmfoundation.org/policies/nominatim/"
                ),
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 2. Confirmation gate
        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="confirmation_required",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message=(
                    "Nominatim geocoding requires explicit user confirmation. "
                    "This will transmit the query to nominatim.openstreetmap.org."
                ),
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 3. Route forward vs reverse based on input_type
        if tool_input.input_type in ("coordinates",):
            return await self._reverse_geocode(raw_val, tool_input)
        else:
            return await self._forward_geocode(raw_val, tool_input)

    async def _forward_geocode(self, query: str, tool_input: OSINTToolInput) -> OSINTToolOutput:
        """Forward geocoding: place name → coordinates + metadata."""
        cache_key = _cache_key("forward", query)
        ttl = getattr(settings, "NOMINATIM_CACHE_TTL", self.metadata.default_cache_ttl)
        cached = get_osint_cached_response(cache_key, ttl)

        raw_data: dict[str, Any]
        was_cached = cached is not None

        if not was_cached:
            base_url = getattr(
                settings, "NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org"
            )
            user_agent = getattr(
                settings, "NOMINATIM_USER_AGENT", "FraudTrace/1.0 (osint-research)"
            )
            timeout = float(getattr(settings, "NOMINATIM_TIMEOUT_SECONDS", 10.0))

            try:
                await _throttle_nominatim()
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.get(
                        f"{base_url}/search",
                        params={"q": query, "format": "json", "limit": 1, "addressdetails": 1},
                        headers={"User-Agent": user_agent, "Accept-Language": "en"},
                    )
            except httpx.TimeoutException:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="timeout",
                    input_type=tool_input.input_type,
                    input_value=query,
                    error_message="Nominatim request timed out.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )
            except httpx.RequestError as e:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="error",
                    input_type=tool_input.input_type,
                    input_value=query,
                    error_message=f"Network error: {e!s}",
                    disclaimer=self.metadata.limitations_disclaimer,
                )

            if resp.status_code == 429:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="rate_limited",
                    input_type=tool_input.input_type,
                    input_value=query,
                    error_message="Rate limited by Nominatim. Reduce query frequency.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )

            if resp.status_code != 200:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="error",
                    input_type=tool_input.input_type,
                    input_value=query,
                    error_message=f"Nominatim returned HTTP {resp.status_code}.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )

            results = resp.json()
            if not isinstance(results, list) or len(results) == 0:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="not_checked",
                    input_type=tool_input.input_type,
                    input_value=query,
                    error_message="No results returned for this query.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )

            raw_data = {"result": results[0], "query": query, "type": "forward"}
            set_osint_cached_response(cache_key, self.metadata.name, raw_data)
            log_osint_usage(self.metadata.name)
        else:
            raw_data = cached  # type: ignore[assignment]

        return self._build_output(raw_data, query, tool_input, was_cached)

    async def _reverse_geocode(
        self, coords_str: str, tool_input: OSINTToolInput
    ) -> OSINTToolOutput:
        """Reverse geocoding: 'lat, lon' string → place metadata."""
        from app.core.geo_validation import parse_coordinate_string

        parsed = parse_coordinate_string(coords_str)
        if parsed is None:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=coords_str,
                error_message=(
                    f"Could not parse '{coords_str}' as 'latitude, longitude'. "
                    "Expected format: '51.5074, -0.1278'"
                ),
                disclaimer=self.metadata.limitations_disclaimer,
            )

        lat, lon = parsed
        cache_key = _cache_key("reverse", f"{lat:.6f},{lon:.6f}")
        ttl = getattr(settings, "NOMINATIM_CACHE_TTL", self.metadata.default_cache_ttl)
        cached = get_osint_cached_response(cache_key, ttl)

        raw_data: dict[str, Any]
        was_cached = cached is not None

        if not was_cached:
            base_url = getattr(
                settings, "NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org"
            )
            user_agent = getattr(
                settings, "NOMINATIM_USER_AGENT", "FraudTrace/1.0 (osint-research)"
            )
            timeout = float(getattr(settings, "NOMINATIM_TIMEOUT_SECONDS", 10.0))

            try:
                await _throttle_nominatim()
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.get(
                        f"{base_url}/reverse",
                        params={"lat": lat, "lon": lon, "format": "json", "addressdetails": 1},
                        headers={"User-Agent": user_agent, "Accept-Language": "en"},
                    )
            except httpx.TimeoutException:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="timeout",
                    input_type=tool_input.input_type,
                    input_value=coords_str,
                    error_message="Nominatim reverse geocoding request timed out.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )
            except httpx.RequestError as e:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="error",
                    input_type=tool_input.input_type,
                    input_value=coords_str,
                    error_message=f"Network error: {e!s}",
                    disclaimer=self.metadata.limitations_disclaimer,
                )

            if resp.status_code == 429:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="rate_limited",
                    input_type=tool_input.input_type,
                    input_value=coords_str,
                    error_message="Rate limited by Nominatim.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )

            if resp.status_code != 200:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="error",
                    input_type=tool_input.input_type,
                    input_value=coords_str,
                    error_message=f"Nominatim returned HTTP {resp.status_code}.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )

            result_json = resp.json()
            if not isinstance(result_json, dict) or "error" in result_json:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="not_checked",
                    input_type=tool_input.input_type,
                    input_value=coords_str,
                    error_message="No place found at these coordinates.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )

            raw_data = {"result": result_json, "query": coords_str, "type": "reverse"}
            set_osint_cached_response(cache_key, self.metadata.name, raw_data)
            log_osint_usage(self.metadata.name)
        else:
            raw_data = cached  # type: ignore[assignment]

        return self._build_output(raw_data, coords_str, tool_input, was_cached)

    def _build_output(
        self,
        raw_data: dict[str, Any],
        query: str,
        tool_input: OSINTToolInput,
        was_cached: bool,
    ) -> OSINTToolOutput:
        result = raw_data.get("result", {})
        if not isinstance(result, dict):
            result = {}

        address: dict[str, Any] = result.get("address", {})

        lat_raw = result.get("lat")
        lon_raw = result.get("lon")
        lat: float | None = float(lat_raw) if lat_raw is not None else None
        lon: float | None = float(lon_raw) if lon_raw is not None else None

        place_label: str | None = result.get("display_name")
        country = address.get("country")
        country_code = address.get("country_code", "").upper() or None
        region = address.get("state") or address.get("region")
        city = (
            address.get("city")
            or address.get("town")
            or address.get("village")
            or address.get("municipality")
        )
        osm_id = str(result.get("osm_id", "")) or None

        raw_it = tool_input.input_type
        input_type_val: Literal["place_name", "coordinates", "geojson", "unknown"] = (
            raw_it if raw_it in ("place_name", "coordinates", "geojson") else "unknown"  # type: ignore[assignment]
        )
        geo_result = GeoVerificationResult(
            original_input=query,
            input_type=input_type_val,
            latitude=lat,
            longitude=lon,
            precision="approximate",
            uncertainty="+-100m to +-1km (Nominatim approximate geocoding)",
            place_label=place_label,
            country=country,
            country_code=country_code,
            region=region,
            city=city,
            osm_id=osm_id,
            source="https://nominatim.openstreetmap.org",
            provider=self.metadata.name,
            retrieved_at=datetime.datetime.now(datetime.UTC).isoformat(),
            confidence="medium",
            limitations=_LIMITATIONS,
            status="success",
        )

        snippet = (
            f"Place: {place_label or 'unknown'} | "
            f"Coordinates: {lat}, {lon} | "
            f"Country: {country or 'unknown'} | "
            f"Attribution: {_OSM_ATTRIBUTION}"
        )

        ev = OSINTEvidenceData(
            source_url="https://nominatim.openstreetmap.org",
            source_domain="nominatim.openstreetmap.org",
            source_type="geocoding",
            title=f"Nominatim Geocoding: {query[:80]}",
            snippet_or_excerpt=snippet,
            raw_data=geo_result.model_dump(),
            normalized_fields={
                "latitude": lat,
                "longitude": lon,
                "place_label": place_label,
                "country": country,
                "country_code": country_code,
                "region": region,
                "city": city,
                "precision": "approximate",
                "uncertainty": "+-100m to +-1km",
                "attribution": _OSM_ATTRIBUTION,
            },
            confidence="medium",
            limitations=_LIMITATIONS,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="success",
            input_type=tool_input.input_type,
            input_value=query,
            evidence_items=[ev],
            cached=was_cached,
            disclaimer=self.metadata.limitations_disclaimer,
        )

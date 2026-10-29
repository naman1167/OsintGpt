"""
Geographic coordinate and GeoJSON validation utilities.

All validation is performed locally — zero network requests.
No person location tracking or live coordinate inference is performed.
"""

import math
from typing import Any, Literal

from pydantic import BaseModel, Field


class CoordinateValidation(BaseModel):
    """Result of validating a latitude/longitude pair."""

    is_valid: bool
    latitude: float | None = None
    longitude: float | None = None
    precision: Literal["exact", "approximate", "unknown"] = "unknown"
    uncertainty: str | None = None
    warnings: list[str] = Field(default_factory=list)
    error_reason: str | None = None


class GeoJSONValidation(BaseModel):
    """Result of validating a GeoJSON object (partial schema check only)."""

    is_valid: bool
    geometry_type: str | None = None
    feature_count: int | None = None
    warnings: list[str] = Field(default_factory=list)
    error_reason: str | None = None


# Coordinate bounds constants
LAT_MIN, LAT_MAX = -90.0, 90.0
LON_MIN, LON_MAX = -180.0, 180.0

# Suspicious coordinate extremes (poles and null-island)
NULL_ISLAND_THRESHOLD = 0.001  # Within ~100m of 0,0

_SUPPORTED_GEOMETRY_TYPES = frozenset(
    {
        "Point",
        "MultiPoint",
        "LineString",
        "MultiLineString",
        "Polygon",
        "MultiPolygon",
        "GeometryCollection",
    }
)


def validate_coordinates(
    latitude: float,
    longitude: float,
    declared_precision: str = "unknown",
) -> CoordinateValidation:
    """
    Validates a latitude/longitude coordinate pair.

    Args:
        latitude: Decimal degrees latitude. Must be in [-90, 90].
        longitude: Decimal degrees longitude. Must be in [-180, 180].
        declared_precision: Investigator-supplied precision hint.

    Returns:
        CoordinateValidation with is_valid, warnings, and precision.
    """
    warnings: list[str] = []

    # Bounds check
    if not (LAT_MIN <= latitude <= LAT_MAX):
        return CoordinateValidation(
            is_valid=False,
            error_reason=f"Latitude {latitude} is out of valid range [{LAT_MIN}, {LAT_MAX}].",
        )
    if not (LON_MIN <= longitude <= LON_MAX):
        return CoordinateValidation(
            is_valid=False,
            error_reason=f"Longitude {longitude} is out of valid range [{LON_MIN}, {LON_MAX}].",
        )

    # NaN / infinity guard
    if math.isnan(latitude) or math.isnan(longitude):
        return CoordinateValidation(is_valid=False, error_reason="NaN coordinate value.")
    if math.isinf(latitude) or math.isinf(longitude):
        return CoordinateValidation(is_valid=False, error_reason="Infinite coordinate value.")

    # Null island warning (0, 0 often indicates missing/default data)
    if abs(latitude) < NULL_ISLAND_THRESHOLD and abs(longitude) < NULL_ISLAND_THRESHOLD:
        warnings.append(
            "Coordinates are near (0, 0) — 'null island'. This often indicates "
            "a missing or default value, not a real geographic location."
        )

    # Pole warning
    if abs(latitude) > 85.0:
        warnings.append(
            "Latitude is near a geographic pole. This may be correct but "
            "is unusual for most OSINT investigation targets."
        )

    # Precision estimation from decimal places
    precision: Literal["exact", "approximate", "unknown"] = "unknown"
    if declared_precision in ("exact", "approximate"):
        # Trust the investigator's explicit declaration
        precision = declared_precision  # type: ignore[assignment]
    else:
        # Auto-detect from decimal place count
        lat_decimals = _count_decimal_places(latitude)
        if lat_decimals >= 5:
            precision = "exact"
        elif lat_decimals >= 2:
            precision = "approximate"
        else:
            precision = "unknown"

    uncertainty: str | None = None
    if precision == "exact":
        uncertainty = "±1 metre (5+ decimal places)"
    elif precision == "approximate":
        uncertainty = "+-100 metres to +-1 km (2-4 decimal places)"
    else:
        uncertainty = "+-10 km or more (0-1 decimal places)"

    return CoordinateValidation(
        is_valid=True,
        latitude=latitude,
        longitude=longitude,
        precision=precision,
        uncertainty=uncertainty,
        warnings=warnings,
    )


def validate_geojson(obj: Any) -> GeoJSONValidation:
    """
    Performs a partial schema validation of a GeoJSON object.
    Checks for required 'type' field and geometry types.
    Does NOT fully validate coordinate arrays or coordinate precision.
    """
    warnings: list[str] = []

    if not isinstance(obj, dict):
        return GeoJSONValidation(is_valid=False, error_reason="GeoJSON must be a JSON object.")

    geo_type = obj.get("type")
    if not geo_type:
        return GeoJSONValidation(is_valid=False, error_reason="Missing 'type' field in GeoJSON.")

    if geo_type == "FeatureCollection":
        features = obj.get("features")
        if not isinstance(features, list):
            return GeoJSONValidation(
                is_valid=False, error_reason="FeatureCollection must have a 'features' array."
            )
        if len(features) == 0:
            warnings.append("FeatureCollection contains zero features.")
        return GeoJSONValidation(
            is_valid=True,
            geometry_type="FeatureCollection",
            feature_count=len(features),
            warnings=warnings,
        )

    if geo_type == "Feature":
        geometry = obj.get("geometry")
        if not isinstance(geometry, dict):
            return GeoJSONValidation(
                is_valid=False, error_reason="Feature must have a 'geometry' object."
            )
        geom_type = geometry.get("type", "unknown")
        if geom_type not in _SUPPORTED_GEOMETRY_TYPES:
            warnings.append(f"Unrecognised geometry type: '{geom_type}'.")
        return GeoJSONValidation(
            is_valid=True,
            geometry_type=f"Feature({geom_type})",
            feature_count=1,
            warnings=warnings,
        )

    if geo_type in _SUPPORTED_GEOMETRY_TYPES:
        return GeoJSONValidation(
            is_valid=True, geometry_type=geo_type, feature_count=None, warnings=warnings
        )

    return GeoJSONValidation(
        is_valid=False,
        error_reason=f"Unrecognised GeoJSON type: '{geo_type}'.",
    )


def parse_coordinate_string(raw: str) -> tuple[float, float] | None:
    """
    Attempts to parse a 'lat, lon' or 'lat lon' string into (latitude, longitude).
    Returns None if parsing fails.
    """
    raw = raw.strip()
    for sep in (",", " ", "\t"):
        parts = raw.split(sep)
        parts = [p.strip() for p in parts if p.strip()]
        if len(parts) == 2:
            try:
                lat = float(parts[0])
                lon = float(parts[1])
                return lat, lon
            except ValueError:
                continue
    return None


def _count_decimal_places(value: float) -> int:
    """Returns the number of decimal places in a float's string representation."""
    s = f"{value}"
    if "." in s:
        return len(s.split(".")[1])
    return 0

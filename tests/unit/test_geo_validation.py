"""Unit tests for geo_validation.py — coordinate and GeoJSON validation."""

import math

from app.core.geo_validation import (
    parse_coordinate_string,
    validate_coordinates,
    validate_geojson,
)


class TestValidateCoordinates:
    def test_valid_coordinates(self) -> None:
        result = validate_coordinates(51.5074, -0.1278)
        assert result.is_valid
        assert result.latitude == 51.5074
        assert result.longitude == -0.1278

    def test_latitude_too_low(self) -> None:
        result = validate_coordinates(-91.0, 0.0)
        assert not result.is_valid
        assert "Latitude" in (result.error_reason or "")

    def test_latitude_too_high(self) -> None:
        result = validate_coordinates(90.1, 0.0)
        assert not result.is_valid

    def test_longitude_too_low(self) -> None:
        result = validate_coordinates(0.0, -181.0)
        assert not result.is_valid
        assert "Longitude" in (result.error_reason or "")

    def test_longitude_too_high(self) -> None:
        result = validate_coordinates(0.0, 180.1)
        assert not result.is_valid

    def test_exact_bounds_are_valid(self) -> None:
        assert validate_coordinates(-90.0, -180.0).is_valid
        assert validate_coordinates(90.0, 180.0).is_valid

    def test_null_island_warning(self) -> None:
        result = validate_coordinates(0.0, 0.0)
        assert result.is_valid
        assert any("null island" in w.lower() for w in result.warnings)

    def test_near_null_island_no_warning(self) -> None:
        result = validate_coordinates(1.0, 1.0)
        assert not any("null island" in w.lower() for w in result.warnings)

    def test_polar_warning(self) -> None:
        result = validate_coordinates(89.5, 0.0)
        assert result.is_valid
        assert any("pole" in w.lower() for w in result.warnings)

    def test_precision_exact(self) -> None:
        result = validate_coordinates(51.123456, -0.123456)
        assert result.precision == "exact"
        assert result.uncertainty is not None

    def test_precision_approximate(self) -> None:
        result = validate_coordinates(51.12, -0.12)
        assert result.precision == "approximate"

    def test_precision_unknown(self) -> None:
        result = validate_coordinates(51.0, -0.0)
        assert result.precision == "unknown"

    def test_nan_rejected(self) -> None:
        result = validate_coordinates(math.nan, 0.0)
        assert not result.is_valid

    def test_declared_precision_respected(self) -> None:
        result = validate_coordinates(51.5, -0.1, declared_precision="exact")
        assert result.precision == "exact"


class TestValidateGeoJSON:
    def test_valid_feature_collection(self) -> None:
        obj = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                    "properties": {},
                }
            ],
        }
        result = validate_geojson(obj)
        assert result.is_valid
        assert result.geometry_type == "FeatureCollection"
        assert result.feature_count == 1

    def test_empty_feature_collection(self) -> None:
        obj = {"type": "FeatureCollection", "features": []}
        result = validate_geojson(obj)
        assert result.is_valid
        assert any("zero features" in w.lower() for w in result.warnings)

    def test_valid_feature(self) -> None:
        obj = {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [0, 0]},
            "properties": {},
        }
        result = validate_geojson(obj)
        assert result.is_valid
        assert "Feature" in (result.geometry_type or "")

    def test_valid_point(self) -> None:
        obj = {"type": "Point", "coordinates": [0, 0]}
        result = validate_geojson(obj)
        assert result.is_valid
        assert result.geometry_type == "Point"

    def test_not_a_dict(self) -> None:
        result = validate_geojson("not a dict")
        assert not result.is_valid

    def test_missing_type(self) -> None:
        result = validate_geojson({"coordinates": [0, 0]})
        assert not result.is_valid

    def test_unknown_type(self) -> None:
        result = validate_geojson({"type": "SomethingUnknown"})
        assert not result.is_valid

    def test_feature_missing_geometry(self) -> None:
        result = validate_geojson({"type": "Feature", "properties": {}})
        assert not result.is_valid

    def test_feature_collection_missing_features(self) -> None:
        result = validate_geojson({"type": "FeatureCollection"})
        assert not result.is_valid


class TestParseCoordinateString:
    def test_comma_separated(self) -> None:
        result = parse_coordinate_string("51.5074, -0.1278")
        assert result == (51.5074, -0.1278)

    def test_space_separated(self) -> None:
        result = parse_coordinate_string("51.5074 -0.1278")
        assert result == (51.5074, -0.1278)

    def test_invalid_string(self) -> None:
        result = parse_coordinate_string("not coordinates")
        assert result is None

    def test_single_value(self) -> None:
        result = parse_coordinate_string("51.5074")
        assert result is None

    def test_leading_trailing_whitespace(self) -> None:
        result = parse_coordinate_string("  51.5074, -0.1278  ")
        assert result == (51.5074, -0.1278)

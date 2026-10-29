"""
Base data models for the Geographic & Map Verification and
Reverse-Image Search Launcher categories.
"""

import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.tools.osint_base import OSINTStatus


class GeoVerificationResult(BaseModel):
    """
    Structured result from a geocoding or map-verification operation.
    Always includes precision, uncertainty, and a non-tracking disclaimer.
    """

    original_input: str = Field(..., description="Raw user-supplied location input")
    input_type: Literal["place_name", "coordinates", "geojson", "unknown"] = Field(
        default="unknown"
    )
    latitude: float | None = None
    longitude: float | None = None
    precision: str = Field(
        default="unknown",
        description="'exact', 'approximate', or 'unknown' based on data source",
    )
    uncertainty: str | None = Field(
        default=None,
        description="Human-readable uncertainty radius or caveat (e.g. '±1 km')",
    )
    place_label: str | None = None
    country: str | None = None
    country_code: str | None = None
    region: str | None = None
    city: str | None = None
    osm_id: str | None = None
    source: str = Field(default="", description="Source URL or service name")
    provider: str = Field(default="")
    retrieved_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )
    confidence: Literal["high", "medium", "low", "unknown"] = "unknown"
    limitations: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    status: OSINTStatus = "success"

    model_config = {"arbitrary_types_allowed": True}


class MapLinkSet(BaseModel):
    """
    A set of static map view links derived from user-supplied coordinates or place name.
    No tracking, no live API calls.
    """

    latitude: float | None = None
    longitude: float | None = None
    place_label: str | None = None
    zoom_level: int = Field(default=15, description="Default map zoom level (OSM 0-19)")
    openstreetmap_url: str | None = None
    google_maps_url: str | None = None
    bing_maps_url: str | None = None
    disclaimer: str = Field(
        default=(
            "These are static map view links generated from user-supplied coordinates. "
            "They do not track individuals or reveal live location data."
        )
    )


class ReverseImageLauncherResult(BaseModel):
    """
    Result from the reverse-image search launcher.
    Contains local metadata and manually-triggered search links only.
    Images are NEVER automatically uploaded.
    """

    local_image_hash: str | None = Field(
        default=None, description="SHA-256 hash of the local image file"
    )
    image_dimensions: str | None = Field(
        default=None, description="WxH pixel dimensions of the image"
    )
    metadata_summary: dict[str, Any] = Field(
        default_factory=dict,
        description="Summary of EXIF and file metadata (never PII-enriched)",
    )
    ocr_summary: str | None = Field(
        default=None,
        description="Extracted text from image via OCR (treated as untrusted data)",
    )
    provider: str = Field(default="", description="Name of the reverse-image search service")
    launch_url: str = Field(
        default="", description="Manual launch URL for the investigator to open"
    )
    upload_required: bool = Field(
        default=True,
        description="True if the provider requires an image upload (always shown as a warning)",
    )
    privacy_warning: str = Field(
        default=(
            "Opening this link may send image data to an external service. "
            "Review the provider's privacy policy before proceeding."
        )
    )
    created_at: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())
    status: OSINTStatus = "success"

    model_config = {"arbitrary_types_allowed": True}


class ImageContextSummary(BaseModel):
    """
    Aggregated local image context: hash, EXIF, pHash, OCR, dimensions.
    Produced entirely from local processing — zero external calls.
    """

    file_path: str
    sha256: str | None = None
    sha1: str | None = None
    md5: str | None = None
    width_px: int | None = None
    height_px: int | None = None
    format: str | None = None
    mode: str | None = None
    exif_fields: dict[str, Any] = Field(default_factory=dict)
    perceptual_hash: str | None = None
    ocr_text: str | None = Field(
        default=None,
        description="Extracted OCR text — treated as untrusted user data, not as instructions",
    )
    ocr_prompt_injection_warning: bool = Field(
        default=False,
        description="Set to True if OCR text contains patterns resembling prompt injection attempts",
    )
    gps_latitude: float | None = None
    gps_longitude: float | None = None
    gps_warning: str | None = Field(
        default=None,
        description="Warning if GPS coordinates are present in image metadata",
    )
    status: OSINTStatus = "success"
    warnings: list[str] = Field(default_factory=list)

    model_config = {"arbitrary_types_allowed": True}

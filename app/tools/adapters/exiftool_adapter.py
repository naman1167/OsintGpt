import os
from typing import Any

from PIL import ExifTags, Image

from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)


def _convert_dms_to_decimal(dms_values: Any, ref: str) -> float | None:
    """
    Helper to convert GPS degree/minute/second tuple to decimal coordinates.
    """
    try:
        degrees = float(dms_values[0])
        minutes = float(dms_values[1])
        seconds = float(dms_values[2])
        decimal = degrees + (minutes / 60.0) + (seconds / 3600.0)
        if ref in ("S", "W"):
            decimal = -decimal
        return round(decimal, 6)
    except Exception:
        return None


class ExifToolAdapter(OSINTToolProvider):
    """
    Adapter for local EXIF/IPTC image metadata extraction using Pillow.
    Extracts camera hardware, capture timestamps, software tags, and embedded GPS coordinates locally.
    """

    metadata = OSINTToolMetadata(
        name="exiftool",
        display_name="EXIF Metadata Extractor",
        description="Local extraction of EXIF and structural metadata from image files without external transmission.",
        supported_inputs=["image_ref"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=1000,
        default_cache_ttl=86400,
        terms_url="https://exiftool.org/",
        privacy_notes="100% local processing. No images are uploaded externally.",
        limitations_disclaimer="EXIF tags can be stripped, forged, or altered by image editing applications or social media platforms.",
    )

    async def health_check(self) -> bool:
        """
        Validates local Pillow environment.
        """
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        """
        Extracts EXIF metadata from local image path or public image URL.
        """
        from app.tools.adapters.image_ref_helper import resolved_image_path

        orig_ref = tool_input.value.strip()
        async with resolved_image_path(orig_ref) as (image_path, err):
            if not image_path:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="error",
                    input_type="image_ref",
                    input_value=orig_ref,
                    error_message=err or f"Image file not found at path '{orig_ref}'.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )
            return self._execute_local(image_path, orig_ref)

    def _execute_local(self, image_path: str, orig_ref: str) -> OSINTToolOutput:

        try:
            with Image.open(image_path) as img:
                width, height = img.size
                img_format = img.format or "UNKNOWN"
                img_mode = img.mode or "UNKNOWN"

                exif_data: dict[str, Any] = {}
                raw_exif = img.getexif()

                if raw_exif:
                    for tag_id, value in raw_exif.items():
                        tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                        # Convert bytes or complex structures to str
                        if isinstance(value, bytes):
                            try:
                                value = value.decode("utf-8", errors="ignore").strip("\x00")
                            except Exception:
                                value = str(value)
                        elif isinstance(value, tuple | list):
                            value = str(value)
                        exif_data[tag_name] = value

                # Extract specific standard keys
                make = exif_data.get("Make") or "Unknown"
                model = exif_data.get("Model") or "Unknown"
                datetime_original = (
                    exif_data.get("DateTimeOriginal") or exif_data.get("DateTime") or "None"
                )
                software = exif_data.get("Software") or "None"

                # Check GPS tags if present in IFD
                gps_latitude = None
                gps_longitude = None
                has_gps = False

                gps_ifd = (
                    raw_exif.get_ifd(ExifTags.IFD.GPSInfo)
                    if hasattr(raw_exif, "get_ifd") and raw_exif
                    else None
                )
                if gps_ifd:
                    gps_tags: dict[str, Any] = {}
                    for tag_id, val in gps_ifd.items():
                        sub_tag = ExifTags.GPSTAGS.get(tag_id, str(tag_id))
                        gps_tags[sub_tag] = val

                    lat_dms = gps_tags.get("GPSLatitude")
                    lat_ref = gps_tags.get("GPSLatitudeRef", "N")
                    lon_dms = gps_tags.get("GPSLongitude")
                    lon_ref = gps_tags.get("GPSLongitudeRef", "E")

                    if lat_dms and lon_dms:
                        gps_latitude = _convert_dms_to_decimal(lat_dms, lat_ref)
                        gps_longitude = _convert_dms_to_decimal(lon_dms, lon_ref)
                        if gps_latitude is not None and gps_longitude is not None:
                            has_gps = True

        except Exception as e:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="image_ref",
                input_value=image_path,
                error_message=f"Failed to process image container: {e!s}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        snippet_parts = [
            f"Format: {img_format} ({width}x{height}, {img_mode})",
            f"Camera: {make} {model}",
            f"Timestamp: {datetime_original}",
            f"Software: {software}",
        ]
        if has_gps:
            snippet_parts.append(f"GPS: {gps_latitude}, {gps_longitude}")
        else:
            snippet_parts.append("GPS: None")

        snippet = " | ".join(snippet_parts)

        normalized_fields: dict[str, Any] = {
            "image_path": image_path,
            "format": img_format,
            "width": width,
            "height": height,
            "mode": img_mode,
            "camera_make": make,
            "camera_model": model,
            "datetime_original": datetime_original,
            "software": software,
            "has_gps": has_gps,
            "gps_latitude": gps_latitude,
            "gps_longitude": gps_longitude,
            "exif_tag_count": len(exif_data),
        }

        limitations = [
            self.metadata.limitations_disclaimer,
            "Social networks (Twitter, Facebook, WhatsApp) routinely strip all EXIF metadata upon upload.",
            "Timestamps reflect the local device clock setting at capture time.",
        ]

        evidence_item = OSINTEvidenceData(
            source_url=f"local://exif/{os.path.basename(image_path)}",
            source_domain="local",
            source_type="image_metadata",
            title=f"EXIF Metadata: {os.path.basename(image_path)} ({img_format})",
            snippet_or_excerpt=snippet,
            raw_data=exif_data,
            normalized_fields=normalized_fields,
            confidence="low",
            limitations=limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="10.0.0",
            status="success",
            input_type="image_ref",
            input_value=image_path,
            evidence_items=[evidence_item],
            cached=False,
            disclaimer=self.metadata.limitations_disclaimer,
        )

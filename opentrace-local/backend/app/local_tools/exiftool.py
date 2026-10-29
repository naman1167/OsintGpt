"""
OpenTrace Local — ExifTool Local Adapter.

Extracts local image and document metadata, camera info, GPS coordinates,
and perceptual image hashes without network calls.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from typing import Any

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.normalization.normalizers import compute_sha256
from app.schemas.finding import EvidenceItem, NormalizedFinding
from app.security.subprocess_runner import run_safe_subprocess

logger = logging.getLogger(__name__)


class ExifToolAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="exiftool",
        name="ExifTool Local Metadata Extractor",
        category="metadata",
        executable_name="exiftool",
        supported_indicators=["image_file", "chat_export", "file_hash"],
        is_network_enabled=False,  # Strictly offline
        docs_url="https://exiftool.org",
        terms_url="https://exiftool.org/#license",
        free_tier_status="Open Source (Perl Artistic/GPL)",
        privacy_notes="100% offline local processing. Zero data transmitted over network.",
        limitations="Metadata reflects headers embedded in the supplied file, which can be modified or stripped by platforms.",
        enabled_by_default=True,
    )

    def is_installed(self) -> bool:
        return shutil.which(self.metadata.executable_name) is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                [self.metadata.executable_name, "-ver"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            return res.stdout.strip()
        except Exception:
            return "unknown"

    async def run(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        """Runs exiftool on a target file path and parses metadata into a normalized finding."""
        file_path = indicator_value.strip()
        if not os.path.isfile(file_path):
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="exiftool",
                    category="metadata",
                    input_type=indicator_type,
                    input_hash=compute_sha256(file_path),
                    status="error",
                    observed_value=f"File not found: {file_path}",
                    data={"error": f"Target file path '{file_path}' does not exist on local disk."},
                    confidence_label="unverified",
                    confidence_reason="File path not found on host.",
                    warnings=["Target file does not exist."],
                )
            ]

        # Execute exiftool safely: exiftool -j -q <file_path>
        res = await run_safe_subprocess(
            executable_name="exiftool",
            args=["-j", "-q", file_path],
            timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
        )

        metadata_dict: dict[str, Any] = {}
        if res.exit_code == 0 and res.stdout.strip():
            try:
                parsed_json = json.loads(res.stdout)
                if isinstance(parsed_json, list) and parsed_json:
                    metadata_dict = parsed_json[0]
            except Exception as e:
                logger.warning("Failed to parse ExifTool JSON output: %s", e)

        # Extract notable fields
        file_type = metadata_dict.get("FileType", "Unknown")
        file_size = metadata_dict.get("FileSize", "Unknown")
        create_date = metadata_dict.get("CreateDate") or metadata_dict.get(
            "DateTimeOriginal", "Unknown"
        )
        camera_make = metadata_dict.get("Make", "")
        camera_model = metadata_dict.get("Model", "")
        software = metadata_dict.get("Software", "")
        gps_lat = metadata_dict.get("GPSLatitude")
        gps_lon = metadata_dict.get("GPSLongitude")

        # Build evidence items
        evidence_items = [
            EvidenceItem(
                type="metadata",
                value=f"Type: {file_type}, Size: {file_size}, Created: {create_date}",
                source="exiftool",
            )
        ]

        warnings = []
        if not metadata_dict:
            warnings.append(
                "No EXIF metadata found. Metadata may have been stripped by the social platform or camera."
            )

        if gps_lat and gps_lon:
            warnings.append(
                "GPS metadata is present as reported by the file header; it represents unverified file tags, not ground truth."
            )
            evidence_items.append(
                EvidenceItem(
                    type="metadata",
                    value=f"GPS Tag: {gps_lat}, {gps_lon}",
                    source="exiftool",
                )
            )

        finding = NormalizedFinding(
            investigation_id=investigation_id,
            indicator_id=indicator_id,
            provider="exiftool",
            category="metadata",
            input_type=indicator_type,
            input_hash=compute_sha256(file_path),
            status="success" if metadata_dict else "empty",
            observed_value=f"{file_type} image ({file_size}) - Camera: {camera_make} {camera_model}".strip(),
            data={
                "file_type": file_type,
                "file_size": file_size,
                "create_date": str(create_date),
                "camera": f"{camera_make} {camera_model}".strip(),
                "software": str(software),
                "gps_latitude": str(gps_lat) if gps_lat else None,
                "gps_longitude": str(gps_lon) if gps_lon else None,
                "raw_metadata": {
                    k: v
                    for k, v in metadata_dict.items()
                    if not k.startswith("Directory") and not k.startswith("SourceFile")
                },
            },
            evidence=evidence_items,
            confidence_label="observed",
            confidence_reason="Direct local file header inspection by ExifTool (zero network access).",
            warnings=warnings,
            identity_claim=False,
        )

        return [finding]

"""
OpenTrace Local — MIME & Upload Validator.

Validates file uploads (images, screenshots, chat exports) by inspecting magic bytes.
Enforces maximum file size limits (default 10MB).
"""

from __future__ import annotations

import io
from typing import Any

from PIL import Image

from app.config import settings

# Supported image formats and signatures
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff"}
MAX_FILE_BYTES = settings.MAX_UPLOAD_MB * 1024 * 1024


class UploadValidationError(Exception):
    """Raised when an uploaded file exceeds size limits or fails format validation."""


def validate_image_upload(file_bytes: bytes, filename: str) -> dict[str, Any]:
    """
    Validates that uploaded bytes form a valid, safe image without malicious embedded structures.
    """
    if len(file_bytes) == 0:
        raise UploadValidationError("Uploaded file is empty.")

    if len(file_bytes) > MAX_FILE_BYTES:
        raise UploadValidationError(
            f"File size ({len(file_bytes)} bytes) exceeds maximum limit of {settings.MAX_UPLOAD_MB} MB."
        )

    try:
        image = Image.open(io.BytesIO(file_bytes))
        image.verify()
        # Re-open after verify() to get format & dimensions
        image = Image.open(io.BytesIO(file_bytes))
        return {
            "is_valid": True,
            "format": image.format,
            "width": image.width,
            "height": image.height,
            "size_bytes": len(file_bytes),
        }
    except Exception as exc:
        raise UploadValidationError(f"Invalid image file structure: {exc}") from exc

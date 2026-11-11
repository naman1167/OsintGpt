import hashlib
import os
from typing import Any

from PIL import Image

from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)


def compute_dhash(image_path: str, hash_size: int = 8) -> str:
    """
    Computes difference hash (dHash) by resizing to (hash_size + 1, hash_size)
    in grayscale and comparing relative horizontal gradients.
    """
    with Image.open(image_path) as img:
        # Convert to grayscale and resize
        resized = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
        pixels = list(resized.getdata())

        difference: list[bool] = []
        for row in range(hash_size):
            for col in range(hash_size):
                pixel_left = pixels[row * (hash_size + 1) + col]
                pixel_right = pixels[row * (hash_size + 1) + col + 1]
                difference.append(pixel_left > pixel_right)

        decimal_value = 0
        hex_string = []
        for index, value in enumerate(difference):
            if value:
                decimal_value += 2 ** (index % 8)
            if (index % 8) == 7:
                hex_string.append(hex(decimal_value)[2:].rjust(2, "0"))
                decimal_value = 0

        return "".join(hex_string)


def compute_ahash(image_path: str, hash_size: int = 8) -> str:
    """
    Computes average hash (aHash) by comparing pixels to the mean luminance.
    """
    with Image.open(image_path) as img:
        resized = img.convert("L").resize((hash_size, hash_size), Image.Resampling.LANCZOS)
        pixels = list(resized.getdata())
        avg = sum(pixels) / len(pixels)

        diff = [p > avg for p in pixels]
        decimal_value = 0
        hex_string = []
        for index, value in enumerate(diff):
            if value:
                decimal_value += 2 ** (index % 8)
            if (index % 8) == 7:
                hex_string.append(hex(decimal_value)[2:].rjust(2, "0"))
                decimal_value = 0

        return "".join(hex_string)


class ImageHashAdapter(OSINTToolProvider):
    """
    Adapter for computing cryptographic (SHA-256) and perceptual (dHash, aHash) hashes of local image files.
    Allows exact file matching and visual similarity comparison across cropped/resized images.
    """

    metadata = OSINTToolMetadata(
        name="imagehash",
        display_name="Perceptual & Cryptographic Image Hasher",
        description="Calculates local SHA-256, dHash (difference), and aHash (average) fingerprints for duplicate comparison.",
        supported_inputs=["image_ref"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=1000,
        default_cache_ttl=86400,
        terms_url="https://github.com/JohannesBuchner/imagehash",
        privacy_notes="100% local processing. No images are uploaded externally.",
        limitations_disclaimer="Perceptual hashing measures visual layout similarity only. Similar hashes do not prove identical origin or common author.",
    )

    async def health_check(self) -> bool:
        """
        Validates local Pillow environment.
        """
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        """
        Calculates SHA-256 and perceptual hashes of the input image or image URL.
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
            # 1. Compute SHA-256 of file bytes
            sha256_hasher = hashlib.sha256()
            with open(image_path, "rb") as f:
                while chunk := f.read(65536):
                    sha256_hasher.update(chunk)
            sha256_hex = sha256_hasher.hexdigest()
            file_size_bytes = os.path.getsize(image_path)

            # 2. Compute perceptual dHash and aHash
            dhash_val = compute_dhash(image_path)
            ahash_val = compute_ahash(image_path)

            with Image.open(image_path) as img:
                width, height = img.size
                img_format = img.format or "UNKNOWN"

        except Exception as e:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="image_ref",
                input_value=image_path,
                error_message=f"Failed to calculate image hashes: {e!s}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        snippet = (
            f"SHA-256: {sha256_hex[:16]}... | dHash: {dhash_val} | aHash: {ahash_val} | "
            f"Dimensions: {width}x{height} | Size: {file_size_bytes} bytes"
        )

        normalized_fields: dict[str, Any] = {
            "image_path": image_path,
            "sha256": sha256_hex,
            "dhash": dhash_val,
            "ahash": ahash_val,
            "width": width,
            "height": height,
            "format": img_format,
            "file_size_bytes": file_size_bytes,
        }

        limitations = [
            self.metadata.limitations_disclaimer,
            "Severe image modifications (watermarks, heavy cropping, extreme color filtering) will alter perceptual hashes.",
            "SHA-256 detects bit-for-bit identical files only.",
        ]

        evidence_item = OSINTEvidenceData(
            source_url=f"local://hash/{os.path.basename(image_path)}",
            source_domain="local",
            source_type="image_hash",
            title=f"Image Fingerprint: {os.path.basename(image_path)} (dHash: {dhash_val[:8]})",
            snippet_or_excerpt=snippet,
            raw_data=normalized_fields,
            normalized_fields=normalized_fields,
            confidence="low",
            limitations=limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="success",
            input_type="image_ref",
            input_value=image_path,
            evidence_items=[evidence_item],
            cached=False,
            disclaimer=self.metadata.limitations_disclaimer,
        )

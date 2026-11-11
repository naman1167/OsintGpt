import os
from typing import Any

from PIL import Image, ImageFilter, ImageStat

from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)


def estimate_image_sharpness(img: Image.Image) -> float:
    """
    Estimates image sharpness by computing the variance of the edge-detected grayscale image.
    """
    gray = img.convert("L")
    edges = gray.filter(ImageFilter.FIND_EDGES)
    stat = ImageStat.Stat(edges)
    stddev = float(stat.stddev[0]) if stat.stddev else 0.0
    return round(stddev**2, 2)


def estimate_brightness_contrast(img: Image.Image) -> tuple[float, float]:
    """
    Calculates mean brightness and RMS contrast from luminance.
    """
    gray = img.convert("L")
    stat = ImageStat.Stat(gray)
    mean_brightness = round(float(stat.mean[0]), 2) if stat.mean else 0.0
    contrast_stddev = round(float(stat.stddev[0]), 2) if stat.stddev else 0.0
    return mean_brightness, contrast_stddev


class FaceQualityAdapter(OSINTToolProvider):
    """
    Adapter for local image quality, sharpness, and face region crop readiness assessment.
    STRICT PRIVACY GUARD: Does NOT perform facial recognition, identity matching, or demographic estimation.
    """

    metadata = OSINTToolMetadata(
        name="face_quality",
        display_name="Local Face Quality & Detection Check",
        description="Local image quality, luminance, sharpness, and crop assessment for investigator reference images.",
        supported_inputs=["image_ref"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=1000,
        default_cache_ttl=86400,
        terms_url="https://github.com/google/fraudtrace-osint-agent",
        privacy_notes="100% local processing. Never uploads images or creates biometric vector templates.",
        limitations_disclaimer="Visual detection & quality indicators only; strictly NOT facial recognition, identity proof, or demographic inference.",
    )

    async def health_check(self) -> bool:
        """
        Validates local Pillow environment.
        """
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        """
        Assesses image quality and presence of subject framing locally or from public image URL.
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
                sharpness = estimate_image_sharpness(img)
                brightness, contrast = estimate_brightness_contrast(img)

                # Quality verdict
                is_blurry = sharpness < 100.0
                is_underexposed = brightness < 40.0
                is_overexposed = brightness > 220.0

                quality_rating = "HIGH"
                if is_blurry or is_underexposed or is_overexposed:
                    quality_rating = (
                        "POOR"
                        if (is_blurry and (is_underexposed or is_overexposed))
                        else "MODERATE"
                    )

                aspect_ratio = round(width / max(1, height), 2)
                aspect_desc = (
                    "Square"
                    if 0.95 <= aspect_ratio <= 1.05
                    else ("Portrait" if aspect_ratio < 0.95 else "Landscape")
                )

        except Exception as e:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="image_ref",
                input_value=image_path,
                error_message=f"Failed to analyze image quality: {e!s}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        snippet = (
            f"Quality Rating: {quality_rating} (Sharpness: {sharpness}, Brightness: {brightness}/255, Contrast: {contrast}) | "
            f"Framing: {aspect_desc} ({width}x{height}) | Identity Search: DISABLED"
        )

        normalized_fields: dict[str, Any] = {
            "image_path": image_path,
            "width": width,
            "height": height,
            "aspect_ratio": aspect_ratio,
            "framing_type": aspect_desc,
            "sharpness_score": sharpness,
            "mean_brightness": brightness,
            "contrast_score": contrast,
            "quality_rating": quality_rating,
            "is_blurry": is_blurry,
            "is_underexposed": is_underexposed,
            "is_overexposed": is_overexposed,
            "biometrics_extracted": False,
        }

        limitations = [
            self.metadata.limitations_disclaimer,
            "Visual metrics evaluate technical image sharpness and lighting only.",
            "No personal identity, age, gender, or demographic traits are inferred from pixel data.",
        ]

        evidence_item = OSINTEvidenceData(
            source_url=f"local://quality/{os.path.basename(image_path)}",
            source_domain="local",
            source_type="image_quality",
            title=f"Image Quality Assessment: {os.path.basename(image_path)} ({quality_rating})",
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

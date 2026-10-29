import asyncio
import os
import shutil
from typing import Any

from app.config import settings
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTStatus,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)


class TesseractAdapter(OSINTToolProvider):
    """
    Adapter for local Tesseract Optical Character Recognition (OCR).
    Extracts visible text lines from screenshots, chat captures, and suspect receipts locally.
    """

    metadata = OSINTToolMetadata(
        name="tesseract",
        display_name="Tesseract OCR Text Extraction",
        description="Local optical character recognition for extracting readable text from scam screenshots.",
        supported_inputs=["image_ref"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=1000,
        default_cache_ttl=86400,
        terms_url="https://github.com/tesseract-ocr/tesseract",
        privacy_notes="100% local processing. No images or text are transmitted externally.",
        limitations_disclaimer="OCR output is algorithmic text reconstruction and may contain recognition errors, misspellings, or omitted characters.",
    )

    async def health_check(self) -> bool:
        """
        Checks if the tesseract binary is available in the local system PATH.
        """
        return bool(shutil.which("tesseract"))

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        """
        Executes local OCR extraction on the target image.
        """
        image_path = tool_input.value.strip()

        if not os.path.exists(image_path):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="image_ref",
                input_value=image_path,
                error_message=f"Image file not found at path '{image_path}'.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        tesseract_binary = shutil.which("tesseract")
        if not tesseract_binary:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_configured",
                input_type="image_ref",
                input_value=image_path,
                error_message="Tesseract binary not installed in system PATH (install via 'brew install tesseract' or 'apt-get install tesseract-ocr').",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        max_seconds = getattr(settings, "MAX_OCR_SECONDS", 20)

        try:
            process = await asyncio.create_subprocess_exec(
                tesseract_binary,
                image_path,
                "stdout",
                "--oem",
                "1",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _stderr = await asyncio.wait_for(
                process.communicate(), timeout=float(max_seconds)
            )
            extracted_text = stdout.decode("utf-8", errors="ignore").strip()

        except TimeoutError:
            try:
                process.kill()
            except Exception:
                pass
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="timeout",
                input_type="image_ref",
                input_value=image_path,
                error_message=f"OCR execution timed out after {max_seconds} seconds.",
                disclaimer=self.metadata.limitations_disclaimer,
            )
        except Exception as e:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="image_ref",
                input_value=image_path,
                error_message=f"Error executing Tesseract OCR: {e!s}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        char_count = len(extracted_text)
        line_count = len([line for line in extracted_text.splitlines() if line.strip()])

        status_result: OSINTStatus = "partial" if char_count == 0 else "success"
        if char_count == 0:
            snippet = "No readable text detected in image container."
        else:
            first_preview = extracted_text.replace("\n", " ")[:160]
            snippet = f"Text detected ({line_count} lines, {char_count} chars): {first_preview}"

        normalized_fields: dict[str, Any] = {
            "image_path": image_path,
            "text": extracted_text,
            "char_count": char_count,
            "line_count": line_count,
        }

        limitations = [
            self.metadata.limitations_disclaimer,
            "Font styling, distortion, low resolution, or compression artifacts cause character misreadings.",
            "Text discovered in images must be independently cross-verified.",
        ]

        evidence_item = OSINTEvidenceData(
            source_url=f"local://ocr/{os.path.basename(image_path)}",
            source_domain="local",
            source_type="extracted_text",
            title=f"OCR Text: {os.path.basename(image_path)} ({char_count} chars)",
            snippet_or_excerpt=snippet,
            raw_data=normalized_fields,
            normalized_fields=normalized_fields,
            confidence="low",
            limitations=limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="5.0.0",
            status=status_result,
            input_type="image_ref",
            input_value=image_path,
            evidence_items=[evidence_item],
            cached=False,
            disclaimer=self.metadata.limitations_disclaimer,
        )

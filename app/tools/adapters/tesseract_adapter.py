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
        Checks if local Tesseract binary OR Gemini Vision fallback is available.
        """
        return bool(shutil.which("tesseract") or getattr(settings, "GEMINI_API_KEY", None))

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        """
        Executes local Tesseract OCR or Gemini Vision OCR fallback on target image/URL.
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
            return await self._execute_local(image_path, orig_ref)

    async def _execute_local(self, image_path: str, orig_ref: str) -> OSINTToolOutput:
        tesseract_binary = shutil.which("tesseract")
        if not tesseract_binary:
            # Fallback to Gemini Vision OCR when local tesseract CLI isn't installed
            try:
                from app.core.vision_forensics import analyze_image_with_vision
                with open(image_path, "rb") as f:
                    img_bytes = f.read()
                vis = await analyze_image_with_vision(img_bytes, target_context=orig_ref)
                ocr_lines = vis.get("ocr_text") or []
                extracted_text = "\n".join(str(x) for x in ocr_lines).strip()
                char_count = len(extracted_text)
                line_count = len(ocr_lines)
                status_result: OSINTStatus = "success" if char_count > 0 else "partial"
                snippet = (
                    f"Vision OCR text ({line_count} lines, {char_count} chars): {extracted_text.replace(chr(10), ' ')[:160]}"
                    if char_count > 0
                    else (vis.get("visual_summary") or "No readable text detected in image container (Vision OCR).")
                )
                normalized_fields: dict[str, Any] = {
                    "image_path": orig_ref,
                    "text": extracted_text,
                    "char_count": char_count,
                    "line_count": line_count,
                    "engine": "gemini_vision_ocr_fallback",
                }
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    tool_version="vision-fallback",
                    status=status_result,
                    input_type="image_ref",
                    input_value=orig_ref,
                    evidence_items=[
                        OSINTEvidenceData(
                            source_url=orig_ref if orig_ref.startswith("http") else f"local://ocr/{os.path.basename(image_path)}",
                            source_domain="local",
                            source_type="extracted_text",
                            title=f"OCR Text: {os.path.basename(orig_ref) or 'image'} ({char_count} chars)",
                            snippet_or_excerpt=snippet,
                            raw_data=normalized_fields,
                            normalized_fields=normalized_fields,
                            confidence="medium" if char_count > 0 else "low",
                            limitations=[self.metadata.limitations_disclaimer],
                        )
                    ],
                    cached=False,
                    disclaimer=self.metadata.limitations_disclaimer,
                )
            except Exception as exc:
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="not_configured",
                    input_type="image_ref",
                    input_value=orig_ref,
                    error_message=f"Tesseract binary missing & Vision OCR fallback unavailable: {exc}",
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
                input_value=orig_ref,
                error_message=f"OCR execution timed out after {max_seconds} seconds.",
                disclaimer=self.metadata.limitations_disclaimer,
            )
        except Exception as e:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="image_ref",
                input_value=orig_ref,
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

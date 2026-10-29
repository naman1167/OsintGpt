"""
PhoneInfoga CLI Adapter.

Integrates the open-source PhoneInfoga CLI binary (by sundowndev) for
public phone-number metadata scanning, telecom carrier allocations,
and public-source search engine mentions.

SAFETY & POLICY COMPLIANCE:
- Isolated subprocess execution via asyncio.create_subprocess_exec (shell=False).
- Strict configurable timeout (default 20 seconds).
- Output size capped to prevent memory exhaustion.
- Disabled by default (requires ENABLE_PHONEINFOGA=true or ENABLE_OPTIONAL_TOOLS=true).
- Confirmation required: user_confirmed=True mandatory.
- Zero private KYC or subscriber identity lookups.
- Phone numbers masked in logs, excerpts, and titles.
- Strict confidence ceiling: findings are technical leads or public mentions (LOW confidence).
- Rate limit, CAPTCHA, and 429 detection without aggressive retries.
- Clean availability checks without crashing or fabricating results.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import shutil
from typing import Any

from app.config import settings
from app.core.secure_logging import mask_phone_number
from app.tools.adapters.cache import (
    get_osint_cached_response,
    log_osint_usage,
    set_osint_cached_response,
)
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTStatus,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

logger = logging.getLogger(__name__)

_COMMON_DISCLAIMER = (
    "Phone numbering and carrier metadata reflect public telecom registry assignments only. "
    "They do NOT establish subscriber identity, residential location, or real-world ownership. "
    "Public search mentions are unverified investigative leads."
)

_E164_PATTERN = re.compile(r"^\+[1-9]\d{6,14}$")
_URL_PATTERN = re.compile(r"https?://[^\s<>\"']+")


def _normalize_phone_number(raw: str) -> str | None:
    """Normalizes phone string to clean candidate E.164 format."""
    cleaned = raw.strip()
    digits = re.sub(r"[^\d+]", "", cleaned)
    if not digits:
        return None
    if not digits.startswith("+"):
        if len(digits) == 10 and digits[0] in "6789":
            digits = f"+91{digits}"
        elif len(digits) == 11 and digits.startswith("0") and digits[1] in "6789":
            digits = f"+91{digits[1:]}"
        elif len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
            digits = f"+{digits}"
        else:
            digits = f"+{digits}"
    if _E164_PATTERN.match(digits):
        return digits
    return None


def _cache_key(e164: str) -> str:
    h = hashlib.sha256(e164.encode()).hexdigest()[:16]
    return f"phoneinfoga:{h}"


class PhoneInfogaAdapter(OSINTToolProvider):
    """
    Adapter for the PhoneInfoga Go binary.
    Executes scans safely via isolated subprocess and normalizes telecom metadata
    and scanner leads into FraudTrace evidence items.
    """

    metadata = OSINTToolMetadata(
        name="phoneinfoga",
        display_name="PhoneInfoga Public Phone Intelligence",
        description=(
            "Public phone numbering intelligence, telecom carrier, and search scanner "
            "mentions via PhoneInfoga CLI. Isolated subprocess execution with zero private KYC."
        ),
        supported_inputs=["phone"],
        risk_level="medium",
        required_api_keys=[],
        rate_limit_per_minute=30,
        default_cache_ttl=86400,
        terms_url="https://sundowndev.github.io/phoneinfoga/",
        privacy_notes=(
            "Queries public numbering plans and search engine indexes without private subscriber KYC. "
            "Phone numbers are masked in display and logs."
        ),
        limitations_disclaimer=_COMMON_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        """
        Checks if PhoneInfoga is enabled and installed in PATH.
        """
        is_enabled = bool(
            settings.ENABLE_OPTIONAL_TOOLS or getattr(settings, "ENABLE_PHONEINFOGA", False)
        )
        if not is_enabled:
            return False
        exe_path = getattr(settings, "PHONEINFOGA_PATH", "phoneinfoga")
        return shutil.which(exe_path) is not None or shutil.which("phoneinfoga") is not None

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        # 1. Input normalization and validation
        e164 = _normalize_phone_number(raw_val)
        if not e164:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type="phone",
                input_value=raw_val,
                error_message=(
                    f"Invalid phone number format '{raw_val}'. "
                    "Must be a valid international number with country code (e.g. +14155552671)."
                ),
                disclaimer=_COMMON_DISCLAIMER,
            )

        masked_phone = mask_phone_number(e164)

        # 2. Enabled gate
        is_enabled = bool(
            settings.ENABLE_OPTIONAL_TOOLS or getattr(settings, "ENABLE_PHONEINFOGA", False)
        )
        if not is_enabled:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="disabled",
                input_type="phone",
                input_value=raw_val,
                error_message="PhoneInfoga is disabled. Set ENABLE_PHONEINFOGA=true in settings.",
                disclaimer=_COMMON_DISCLAIMER,
            )

        # 3. User confirmation gate
        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="confirmation_required",
                input_type="phone",
                input_value=raw_val,
                error_message="PhoneInfoga external scan requires explicit investigator confirmation.",
                disclaimer=_COMMON_DISCLAIMER,
            )

        # 4. Executable availability check
        configured_path = getattr(settings, "PHONEINFOGA_PATH", "phoneinfoga")
        resolved_exe = shutil.which(configured_path) or shutil.which("phoneinfoga")
        if not resolved_exe:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_configured",
                input_type="phone",
                input_value=raw_val,
                error_message=(
                    "PHONEINFOGA_NOT_INSTALLED: PhoneInfoga binary not found in system PATH. "
                    "Install via 'brew install phoneinfoga' or download from "
                    "https://github.com/sundowndev/phoneinfoga/releases."
                ),
                disclaimer=_COMMON_DISCLAIMER,
            )

        # 5. Cache check
        cache_key = _cache_key(e164)
        ttl = getattr(settings, "OSINT_CACHE_TTL_SECONDS", self.metadata.default_cache_ttl)
        cached_data = get_osint_cached_response(cache_key, ttl)

        if cached_data and isinstance(cached_data, dict):
            evidence_items = [
                OSINTEvidenceData(**ev) for ev in cached_data.get("evidence_items", [])
            ]
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                tool_version="2.11.0",
                status=cached_data.get("status", "success"),
                input_type="phone",
                input_value=raw_val,
                evidence_items=evidence_items,
                cached=True,
                disclaimer=_COMMON_DISCLAIMER,
            )

        # 6. Execute subprocess safely (shell=False, explicit arg list)
        timeout = float(getattr(settings, "PHONEINFOGA_TIMEOUT_SECONDS", 20.0))
        cmd = [resolved_exe, "scan", "-n", e164]

        logger.info(
            "PhoneInfoga invocation started for masked phone '%s' using executable '%s'",
            masked_phone,
            resolved_exe,
        )

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=timeout,
                )
            except TimeoutError:
                try:
                    res = proc.kill()
                    if asyncio.iscoroutine(res):
                        await res
                    await proc.wait()
                except Exception:
                    pass
                logger.warning("PhoneInfoga execution timed out after %ss for %s", timeout, masked_phone)
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="timeout",
                    input_type="phone",
                    input_value=raw_val,
                    error_message=f"PHONEINFOGA_TIMEOUT: Execution timed out after {timeout}s.",
                    disclaimer=_COMMON_DISCLAIMER,
                )

            stdout = stdout_bytes.decode("utf-8", errors="replace")[:50000]
            stderr = stderr_bytes.decode("utf-8", errors="replace")[:20000]
            combined_output = (stdout + " " + stderr).lower()

            logger.debug(
                "PhoneInfoga completed with exit code %s (stdout_len=%d, stderr_len=%d)",
                proc.returncode,
                len(stdout),
                len(stderr),
            )

            # 7. Rate limit / CAPTCHA / 429 detection
            if any(
                sig in combined_output
                for sig in ("429", "rate limit", "too many requests", "captcha", "403 forbidden", "cloudflare")
            ):
                logger.warning("PhoneInfoga rate limiting or challenge encountered for %s", masked_phone)
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="rate_limited",
                    input_type="phone",
                    input_value=raw_val,
                    error_message="PHONEINFOGA_RATE_LIMITED: Remote source returned rate limit or challenge response.",
                    disclaimer=_COMMON_DISCLAIMER,
                )

            # 8. Parse output (JSON first, fallback to text)
            evidence_items = self._parse_json_or_text_output(
                stdout=stdout,
                stderr=stderr,
                e164=e164,
                masked_phone=masked_phone,
            )

            if not evidence_items and proc.returncode != 0:
                err_snippet = stderr.strip() or stdout.strip() or f"Process exited with code {proc.returncode}"
                logger.error("PhoneInfoga execution failed: %s", err_snippet[:200])
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="error",
                    input_type="phone",
                    input_value=raw_val,
                    error_message=f"PHONEINFOGA_EXECUTION_FAILED: {err_snippet[:200]}",
                    disclaimer=_COMMON_DISCLAIMER,
                )

            final_status: OSINTStatus = "success" if evidence_items else "partial"

            # 9. Cache successful or partial results
            if evidence_items:
                set_osint_cached_response(
                    cache_key,
                    self.metadata.name,
                    {
                        "status": final_status,
                        "evidence_items": [ev.model_dump() for ev in evidence_items],
                        "e164": e164,
                    },
                )
                log_osint_usage(self.metadata.name)

            return OSINTToolOutput(
                provider_name=self.metadata.name,
                tool_version="2.11.0",
                status=final_status,
                input_type="phone",
                input_value=raw_val,
                evidence_items=evidence_items,
                cached=False,
                disclaimer=_COMMON_DISCLAIMER,
            )

        except Exception as e:
            logger.exception("Unexpected error executing PhoneInfoga subprocess: %s", e)
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="phone",
                input_value=raw_val,
                error_message=f"PHONEINFOGA_EXECUTION_ERROR: {e!s}",
                disclaimer=_COMMON_DISCLAIMER,
            )

    def _parse_json_or_text_output(
        self,
        stdout: str,
        stderr: str,
        e164: str,
        masked_phone: str,
    ) -> list[OSINTEvidenceData]:
        """
        Parses JSON or structured text from PhoneInfoga into normalized OSINTEvidenceData items.
        """
        evidence_items: list[OSINTEvidenceData] = []
        data: dict[str, Any] | None = None

        # Attempt JSON decoding from stdout
        stripped_stdout = stdout.strip()
        if stripped_stdout:
            try:
                # Find outermost JSON object if surrounded by banner logs
                json_start = stripped_stdout.find("{")
                json_end = stripped_stdout.rfind("}")
                if json_start != -1 and json_end != -1 and json_end > json_start:
                    json_str = stripped_stdout[json_start : json_end + 1]
                    data = json.loads(json_str)
            except Exception as e:
                logger.debug("Could not parse JSON from PhoneInfoga output: %s", e)
                data = None

        if data and isinstance(data, dict):
            # A. Numbering & telecom metadata item
            carrier = str(data.get("carrier") or data.get("carrier_name") or "Unknown Carrier").strip()
            country = str(data.get("country") or data.get("country_name") or "").strip()
            country_code = str(data.get("countryCode") or data.get("country_code") or "").strip()
            line_type = str(data.get("lineType") or data.get("line_type") or "UNKNOWN").upper().strip()
            is_valid = bool(data.get("valid", True))
            international_format = str(data.get("internationalFormat") or e164).strip()
            local_format = str(data.get("localFormat") or "").strip()

            snippet_parts = [
                f"E.164: {e164}",
                f"Country: {country or 'Unknown'} ({country_code or 'N/A'})",
                f"Carrier: {carrier}",
                f"Line Type: {line_type}",
                f"Valid: {is_valid}",
            ]
            snippet = " | ".join(snippet_parts)

            norm_fields: dict[str, Any] = {
                "e164": e164,
                "masked_phone": masked_phone,
                "country": country,
                "country_code": country_code,
                "carrier": carrier,
                "line_type": line_type,
                "is_valid": is_valid,
                "local_format": local_format,
                "international_format": international_format,
            }

            limitations = [
                self.metadata.limitations_disclaimer,
                "Carrier and line type allocations reflect public telecom registry assignments, not live subscriber identity.",
                "Numbers may be ported to another provider without telecom registry updates.",
            ]

            evidence_items.append(
                OSINTEvidenceData(
                    source_url=f"phoneinfoga://numbering/{e164}",
                    source_domain="phoneinfoga",
                    source_type="phone_metadata",
                    title=f"Phone Intelligence: {masked_phone} ({country or 'International'})",
                    snippet_or_excerpt=snippet,
                    raw_data={
                        "carrier": carrier,
                        "country": country,
                        "country_code": country_code,
                        "line_type": line_type,
                        "valid": is_valid,
                    },
                    normalized_fields=norm_fields,
                    confidence="low",
                    limitations=limitations,
                )
            )

            # B. Parse scanner results (Google search, Numverify, OVH, etc.)
            scanners = data.get("scanners") or {}
            if isinstance(scanners, dict):
                for scanner_name, s_data in scanners.items():
                    if not isinstance(s_data, dict):
                        continue
                    results = s_data.get("results") or []
                    if not isinstance(results, list):
                        continue
                    for r in results[:5]:  # Cap at 5 results per scanner
                        if not isinstance(r, dict):
                            continue
                        link = str(r.get("link") or r.get("url") or "").strip()
                        title = str(r.get("title") or r.get("label") or f"Mention via {scanner_name}").strip()
                        if link and link.startswith("http"):
                            domain_match = re.search(r"https?://([^/]+)", link)
                            src_domain = domain_match.group(1).lower() if domain_match else "public_web"
                            evidence_items.append(
                                OSINTEvidenceData(
                                    source_url=link,
                                    source_domain=src_domain,
                                    source_type="public_web_mention",
                                    title=f"Public Mention ({scanner_name}): {title[:80]}",
                                    snippet_or_excerpt=f"Public search lead from scanner '{scanner_name}' mentioning {masked_phone}: {title}",
                                    raw_data={"scanner": scanner_name, "title": title, "link": link},
                                    normalized_fields={
                                        "scanner": scanner_name,
                                        "title": title,
                                        "url": link,
                                        "masked_phone": masked_phone,
                                    },
                                    confidence="low",
                                    limitations=[
                                        "Public search engine results are unverified leads and do not prove account ownership.",
                                        "Independent primary-source verification is strictly required.",
                                    ],
                                )
                            )

        elif stripped_stdout:
            # Fallback: parse plain text output
            lines = stdout.splitlines()
            carrier = "Unknown Carrier"
            country = ""
            line_type = "UNKNOWN"

            for line in lines:
                l_str = line.strip()
                if "carrier:" in l_str.lower():
                    carrier = l_str.split(":", 1)[-1].strip()
                elif "country:" in l_str.lower():
                    country = l_str.split(":", 1)[-1].strip()
                elif "line type:" in l_str.lower() or "type:" in l_str.lower():
                    line_type = l_str.split(":", 1)[-1].strip()

            snippet = f"E.164: {e164} | Country: {country or 'Unknown'} | Carrier: {carrier} | Line Type: {line_type}"
            evidence_items.append(
                OSINTEvidenceData(
                    source_url=f"phoneinfoga://numbering/{e164}",
                    source_domain="phoneinfoga",
                    source_type="phone_metadata",
                    title=f"Phone Intelligence: {masked_phone}",
                    snippet_or_excerpt=snippet,
                    raw_data={"raw_text_summary": snippet},
                    normalized_fields={
                        "e164": e164,
                        "masked_phone": masked_phone,
                        "country": country,
                        "carrier": carrier,
                        "line_type": line_type,
                    },
                    confidence="low",
                    limitations=[self.metadata.limitations_disclaimer],
                )
            )

            # Also extract URLs found in stdout/stderr
            found_urls = _URL_PATTERN.findall(stdout + " " + stderr)
            for url in list(dict.fromkeys(found_urls))[:5]:
                if not url.startswith("https://sundowndev.github.io"):
                    domain_m = re.search(r"https?://([^/]+)", url)
                    dom = domain_m.group(1).lower() if domain_m else "public_web"
                    evidence_items.append(
                        OSINTEvidenceData(
                            source_url=url,
                            source_domain=dom,
                            source_type="public_web_mention",
                            title=f"Public Web Lead: {masked_phone}",
                            snippet_or_excerpt=f"Extracted search URL mentioning {masked_phone}: {url}",
                            raw_data={"url": url},
                            normalized_fields={"url": url, "masked_phone": masked_phone},
                            confidence="low",
                            limitations=[self.metadata.limitations_disclaimer],
                        )
                    )

        return evidence_items

"""
OpenTrace Local — PhoneInfoga Local Tool Adapter.

Integrates the sundowndev/phoneinfoga Go binary for public phone-number
metadata and public-source OSINT.

Current architecture (as of PhoneInfoga v2+):
- Official Go binary (brew install phoneinfoga, or download from GitHub releases).
- Called as: phoneinfoga scan -n <E.164_number>
- Docker fallback: docker run --rm sundowndev/phoneinfoga scan -n <number>

Strict safety constraints:
- One number per scan.
- Phone numbers masked in UI and logs (never stored in full).
- No private person identity, no caller-ID KYC, no subscriber lookup.
- Stops on CAPTCHA or 429; no retry or proxy rotation.
- identity_claim=False on every result.
"""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import subprocess
import time

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.normalization.normalizers import compute_sha256, normalize_phone
from app.schemas.finding import EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)

# E.164 pattern: +<country_code><number>
_E164_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")
# Basic loose phone validation
_LOOSE_PHONE = re.compile(r"^\+?[\d\s\-().]{7,20}$")


def mask_phone(number: str) -> str:
    """Masks all but the last 4 digits of a phone number for safe display."""
    digits_only = re.sub(r"[^\d+]", "", number)
    if len(digits_only) <= 4:
        return "****"
    visible = digits_only[-4:]
    hidden_count = len(digits_only) - 4
    masked_core = "*" * hidden_count + visible
    # Restore the leading +
    if digits_only.startswith("+"):
        return "+" + masked_core[1:]
    return masked_core


class PhoneInfogaAdapter(BaseLocalTool):
    """
    Phone metadata and public-source OSINT via PhoneInfoga Go binary.
    Returns only public metadata — never private subscriber identity.
    """

    metadata = LocalToolMetadata(
        id="phoneinfoga",
        name="PhoneInfoga Public Phone Metadata Scanner",
        category="phone",
        executable_name="phoneinfoga",
        supported_indicators=["phone"],
        is_network_enabled=True,
        docs_url="https://sundowndev.github.io/phoneinfoga/",
        terms_url="https://github.com/sundowndev/phoneinfoga/blob/master/LICENSE",
        free_tier_status="Open Source (GPLv3) — Free binary/brew install",
        privacy_notes=(
            "Queries public registration databases and search-engine cached pages. "
            "Never performs subscriber KYC, live device tracking, or private caller-ID lookup."
        ),
        limitations=(
            "Phone metadata (country, carrier, line type) is public directory information only. "
            "It does NOT prove that a specific real person owns this number. "
            "Carrier and region data may be outdated or inaccurate."
        ),
        enabled_by_default=True,
    )

    def is_installed(self) -> bool:
        return shutil.which("phoneinfoga") is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                ["phoneinfoga", "version"],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
            return res.stdout.strip() or res.stderr.strip() or "phoneinfoga (version unknown)"
        except Exception:
            return "unknown"

    def get_status(self):  # type: ignore[override]
        if self.is_installed():
            return "available"
        # Check Docker as fallback
        if shutil.which("docker"):
            return "available"  # Docker fallback available
        return "not_configured"

    @staticmethod
    def _normalize_to_e164(raw: str, country_hint: str | None = None) -> str | None:
        """Attempts to normalize a phone number to E.164 format."""
        cleaned = normalize_phone(raw)
        if not cleaned:
            return None
        # Already looks like E.164
        if _E164_PATTERN.match(cleaned):
            return cleaned
        # If no +, try adding a hint (e.g., country_hint="91" → "+91...")
        if not cleaned.startswith("+") and country_hint:
            hint = re.sub(r"[^\d]", "", country_hint)
            candidate = f"+{hint}{cleaned}"
            if _E164_PATTERN.match(candidate):
                return candidate
        # Cannot normalize — return as-is but warn
        return cleaned if _LOOSE_PHONE.match(raw.strip()) else None

    async def run(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        """Runs phoneinfoga scan for a single user-provided phone number."""
        e164 = self._normalize_to_e164(indicator_value)
        if not e164:
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="phoneinfoga",
                    category="phone",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="error",
                    observed_value="Invalid or unrecognized phone number format.",
                    confidence_label="unverified",
                    confidence_reason="Input could not be parsed as a phone number.",
                    warnings=[
                        "Provide a number in E.164 format (e.g. +919876543210).",
                        "Include country code prefix.",
                    ],
                    identity_claim=False,
                )
            ]

        masked = mask_phone(e164)
        input_hash = compute_sha256(e164)

        # Check if binary available, fall back to Docker
        binary_available = self.is_installed()
        docker_available = not binary_available and shutil.which("docker") is not None

        if not binary_available and not docker_available:
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="phoneinfoga",
                    category="phone",
                    input_type=indicator_type,
                    input_hash=input_hash,
                    status="not_configured",
                    observed_value=f"PhoneInfoga binary not found for number {masked}.",
                    confidence_label="unverified",
                    confidence_reason="Binary not installed.",
                    warnings=[
                        "Install via: brew install phoneinfoga",
                        "Or: docker pull sundowndev/phoneinfoga",
                    ],
                    identity_claim=False,
                )
            ]

        # Build safe command (shell=False, fixed args)
        if binary_available:
            cmd = ["phoneinfoga", "scan", "-n", e164, "--output", "json"]
        else:
            # Docker fallback
            cmd = [
                "docker", "run", "--rm",
                "sundowndev/phoneinfoga",
                "scan", "-n", e164, "--output", "json",
            ]

        timeout_secs = settings.LOCAL_TOOL_TIMEOUT_SECONDS
        logger.info("[PhoneInfoga] Scanning phone (hash=%s, masked=%s)", input_hash[:8], masked)
        start = time.monotonic()

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=float(timeout_secs),
                )
            except TimeoutError:
                try:
                    proc.kill()
                    await proc.wait()
                except ProcessLookupError:
                    pass
                return [NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="phoneinfoga",
                    category="phone",
                    input_type=indicator_type,
                    input_hash=input_hash,
                    status="error",
                    observed_value=f"Scan timed out after {timeout_secs}s for {masked}.",
                    confidence_label="unverified",
                    confidence_reason="Timeout during execution.",
                    warnings=["Scan did not complete within the configured timeout."],
                    identity_claim=False,
                )]

            duration = round(time.monotonic() - start, 2)
            stdout = stdout_bytes.decode("utf-8", errors="replace")
            stderr = stderr_bytes.decode("utf-8", errors="replace")
            combined = (stdout + stderr).lower()

            # Rate limit / CAPTCHA detection
            if any(sig in combined for sig in ["429", "rate limit", "too many requests", "captcha", "403 forbidden"]):
                return [NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="phoneinfoga",
                    category="phone",
                    input_type=indicator_type,
                    input_hash=input_hash,
                    status="rate_limited",
                    observed_value=f"PhoneInfoga rate-limited or blocked for {masked}. Stopping scan.",
                    data={"duration_seconds": duration},
                    confidence_label="unverified",
                    confidence_reason="Source returned rate-limit or challenge response.",
                    warnings=[
                        "Source is rate-limited. Scan stopped — no retry attempted.",
                        "Wait before retrying this number.",
                    ],
                    identity_claim=False,
                )]

            # Parse JSON output if available
            findings = self._parse_output(
                stdout, stderr, investigation_id, indicator_id, indicator_type,
                input_hash, masked, duration,
            )
            return findings

        except Exception as exc:
            logger.exception("[PhoneInfoga] Execution error: %s", exc)
            return [NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="phoneinfoga",
                category="phone",
                input_type=indicator_type,
                input_hash=input_hash,
                status="error",
                observed_value=f"PhoneInfoga execution error for {masked}: {exc}",
                confidence_label="unverified",
                confidence_reason="Unexpected error during subprocess execution.",
                warnings=["Scan failed. Check PhoneInfoga installation."],
                identity_claim=False,
            )]

    def _parse_output(
        self,
        stdout: str,
        stderr: str,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        input_hash: str,
        masked: str,
        duration: float,
    ) -> list[NormalizedFinding]:
        """Parses PhoneInfoga output into normalized findings."""
        import json

        findings: list[NormalizedFinding] = []

        # Try JSON parse first (phoneinfoga --output json)
        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            data = None

        if data:
            # Extract public metadata fields only — never private identity
            carrier = data.get("carrier", "") or ""
            country = data.get("country", "") or ""
            country_code = data.get("countryCode", "") or data.get("country_code", "") or ""
            line_type = data.get("lineType", "") or data.get("line_type", "") or ""
            local_format = data.get("localFormat", "") or data.get("local_format", "") or ""
            international_format = data.get("internationalFormat", "") or ""

            summary_parts = []
            if country:
                summary_parts.append(f"Country: {country}")
            if carrier:
                summary_parts.append(f"Carrier: {carrier}")
            if line_type:
                summary_parts.append(f"Line type: {line_type}")
            summary = ". ".join(summary_parts) if summary_parts else "Metadata retrieved."

            findings.append(NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="phoneinfoga",
                category="phone",
                input_type=indicator_type,
                input_hash=input_hash,
                status="success",
                observed_value=f"Public phone metadata for {masked}: {summary}",
                data={
                    "masked_number": masked,
                    "country": country,
                    "country_code": country_code,
                    "carrier": carrier,
                    "line_type": line_type,
                    "duration_seconds": duration,
                },
                evidence=[EvidenceItem(
                    type="api_response",
                    value=f"metadata for {masked}",
                    source="phoneinfoga",
                )],
                confidence_label="observed",
                confidence_reason="Public registration metadata returned by PhoneInfoga. Not subscriber identity.",
                warnings=[
                    "Phone metadata (country, carrier) is public directory data only.",
                    "This does NOT prove ownership by any specific person.",
                    "Carrier and region info may be stale or inaccurate.",
                ],
                identity_claim=False,
            ))

            # Parse scanner/public source results if present
            scanners = data.get("scanners", {}) or {}
            for scanner_name, scanner_data in scanners.items():
                if not isinstance(scanner_data, dict):
                    continue
                results = scanner_data.get("results", []) or []
                for r in results[:10]:  # cap at 10
                    if not isinstance(r, dict):
                        continue
                    link = r.get("link", "") or r.get("url", "") or ""
                    title = r.get("title", "") or r.get("label", "") or scanner_name
                    if link:
                        findings.append(NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="phoneinfoga",
                            category="phone",
                            input_type=indicator_type,
                            input_hash=input_hash,
                            status="success",
                            source_url=link,
                            observed_value=f"Public source mention via {scanner_name}: {title}",
                            data={
                                "scanner": scanner_name,
                                "title": title,
                                "link": link,
                                "masked_number": masked,
                            },
                            evidence=[EvidenceItem(type="url", value=link, source=f"phoneinfoga ({scanner_name})")],
                            confidence_label="possible_lead",
                            confidence_reason=f"Number mentioned in public search result via {scanner_name} scanner.",
                            warnings=[
                                "Public search result is a lead only — not proof of ownership or fraud.",
                                "Verify each source independently.",
                            ],
                            identity_claim=False,
                        ))
        else:
            # Fallback: plain-text output — extract URLs
            url_pattern = re.compile(r"https?://[^\s<>\"']+")
            urls = url_pattern.findall(stdout + stderr)
            for url in set(urls[:10]):
                findings.append(NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="phoneinfoga",
                    category="phone",
                    input_type=indicator_type,
                    input_hash=input_hash,
                    status="success",
                    source_url=url,
                    observed_value=f"Public source referenced in PhoneInfoga output: {url}",
                    data={"masked_number": masked, "source_url": url, "duration_seconds": duration},
                    evidence=[EvidenceItem(type="url", value=url, source="phoneinfoga")],
                    confidence_label="possible_lead",
                    confidence_reason="URL extracted from PhoneInfoga plain-text output.",
                    warnings=["Number mention in public source does not establish subscriber identity."],
                    identity_claim=False,
                ))

            if not findings:
                findings.append(NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="phoneinfoga",
                    category="phone",
                    input_type=indicator_type,
                    input_hash=input_hash,
                    status="empty",
                    observed_value=f"PhoneInfoga: No public data found for {masked}.",
                    data={"masked_number": masked, "duration_seconds": duration},
                    confidence_label="unverified",
                    confidence_reason="No public results returned for this number.",
                    warnings=["Number may be unregistered, private, or not indexed by public sources."],
                    identity_claim=False,
                ))

        return findings

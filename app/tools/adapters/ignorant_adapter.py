"""
Ignorant Phone Account Enumerator Adapter.

Integrates the 'ignorant' OSINT tool to passively determine which online platforms
(Instagram, Snapchat, Amazon, etc.) have accounts associated with a given phone number.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import re
import shutil
import sys
from typing import Any

import phonenumbers
from phonenumbers import PhoneNumberType

from app.config import settings
from app.core.secure_logging import mask_phone_number
from app.tools.adapters.cache import (
    get_osint_cached_response,
    log_osint_usage,
    set_osint_cached_response,
)
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

logger = logging.getLogger(__name__)

_DISCLAIMER = (
    "Platform account association reflects public password-recovery / registration indicators only. "
    "This does not provide account access, subscriber KYC, passwords, or legal verification of ownership."
)


def _resolve_ignorant_bin() -> str | None:
    bin_name = getattr(settings, "IGNORANT_PATH", "ignorant")
    cand = shutil.which(bin_name)
    if cand:
        return cand
    venv_cand = os.path.join(sys.prefix, "bin", "ignorant")
    if os.path.isfile(venv_cand) and os.access(venv_cand, os.X_OK):
        return venv_cand
    return None


def _split_phone_components(raw: str) -> tuple[str, str] | None:
    """Extracts (country_code, national_number) from input string."""
    cleaned = raw.strip()
    digits = re.sub(r"[^\d+]", "", cleaned)
    if not digits:
        return None

    # Try libphonenumber parse
    try:
        if digits.startswith("+"):
            p = phonenumbers.parse(digits, None)
        elif len(digits) == 10 and digits[0] in "6789":
            p = phonenumbers.parse(digits, "IN")
        elif len(digits) == 11 and digits.startswith("0") and digits[1] in "6789":
            p = phonenumbers.parse(digits[1:], "IN")
        else:
            p = phonenumbers.parse(f"+{digits}", None)

        if phonenumbers.is_possible_number(p):
            return str(p.country_code), str(p.national_number)
    except Exception:
        pass

    # Fallback heuristic for India
    d_clean = re.sub(r"\D", "", cleaned)
    if len(d_clean) == 10 and d_clean[0] in "6789":
        return "91", d_clean
    if len(d_clean) == 12 and d_clean.startswith("91"):
        return "91", d_clean[2:]
    return None


class IgnorantAdapter(OSINTToolProvider):
    """
    Adapter executing 'ignorant' CLI for phone account enumeration.
    """

    metadata = OSINTToolMetadata(
        name="ignorant",
        display_name="Ignorant Phone Account Enumerator",
        description="Scans major online platforms (Instagram, Snapchat, Amazon) to verify whether accounts exist for a phone number.",
        supported_inputs=["phone"],
        risk_level="medium",
        required_api_keys=[],
        rate_limit_per_minute=10,
        default_cache_ttl=86400,
        terms_url="https://github.com/megadose/ignorant",
        privacy_notes="Probes public account recovery endpoints without sending SMS or modifying account security.",
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        if not getattr(settings, "ENABLE_IGNORANT", True):
            return False
        return _resolve_ignorant_bin() is not None

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()
        parsed_pair = _split_phone_components(raw_val)

        if not parsed_pair:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type="phone",
                input_value=raw_val,
                error_message=f"Could not parse valid country code and national number from '{raw_val}'.",
                disclaimer=_DISCLAIMER,
            )

        cc, nat = parsed_pair
        full_e164 = f"+{cc}{nat}"
        masked_phone = mask_phone_number(full_e164)

        if not getattr(settings, "ENABLE_IGNORANT", True):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="disabled",
                input_type="phone",
                input_value=raw_val,
                error_message="Ignorant tool is disabled in settings.",
                disclaimer=_DISCLAIMER,
            )

        exe_path = _resolve_ignorant_bin()
        if not exe_path:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_configured",
                input_type="phone",
                input_value=raw_val,
                error_message="Ignorant binary not found in virtualenv or PATH.",
                disclaimer=_DISCLAIMER,
            )

        cache_key = f"ignorant:{hashlib.sha256(f'{cc}_{nat}'.encode()).hexdigest()[:16]}"
        cached_data = get_osint_cached_response(cache_key, self.metadata.default_cache_ttl)
        if cached_data and "evidence_items" in cached_data:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="success",
                input_type="phone",
                input_value=raw_val,
                cached=True,
                evidence_items=[OSINTEvidenceData(**item) for item in cached_data["evidence_items"]],
                disclaimer=_DISCLAIMER,
            )

        log_osint_usage(self.metadata.name)
        timeout_sec = getattr(settings, "IGNORANT_TIMEOUT_SECONDS", 25.0)

        cmd = [exe_path, "--no-color", "--no-clear", cc, nat]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            try:
                stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout_sec)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="timeout",
                    input_type="phone",
                    input_value=raw_val,
                    error_message=f"Ignorant process timed out after {timeout_sec}s.",
                    disclaimer=_DISCLAIMER,
                )

            stdout_str = stdout_b.decode("utf-8", errors="ignore")
            evidence_items: list[OSINTEvidenceData] = []

            # Match lines like:
            # [+] instagram.com
            # [-] amazon.com
            # [x] snapchat.com
            # Note: ignore the legend line "[+] Phone number used, [-] Phone number not used..."
            line_pattern = re.compile(r"^\s*\[(\+|\-|x)\]\s+([a-zA-Z0-9-]+\.[a-zA-Z0-9.-]+)", re.MULTILINE)
            matches = line_pattern.findall(stdout_str)

            for sym, domain in matches:
                domain_clean = domain.strip().lower()
                platform_name = domain_clean.split(".")[0].capitalize()

                if sym == "+":
                    # Confirmed registration
                    ev = OSINTEvidenceData(
                        source_url=f"https://{domain_clean}",
                        source_domain=domain_clean,
                        source_type="social_profile_enumeration",
                        title=f"{platform_name} Account Linked: {domain_clean}",
                        snippet_or_excerpt=(
                            f"Account registered on {domain_clean} matching phone {masked_phone}. "
                            "Target phone number confirmed active in platform recovery registry."
                        ),
                        raw_data={
                            "platform": platform_name,
                            "domain": domain_clean,
                            "status": "registered",
                            "phone": masked_phone,
                        },
                        normalized_fields={
                            "platform": platform_name,
                            "domain": domain_clean,
                            "account_registered": True,
                        },
                        confidence="high",
                        limitations=[
                            "Confirms that an account exists registered to this phone number.",
                            "Does not reveal username, bio, or credentials.",
                        ],
                    )
                    evidence_items.append(ev)

                elif sym == "-":
                    ev = OSINTEvidenceData(
                        source_url=f"https://{domain_clean}",
                        source_domain=domain_clean,
                        source_type="social_profile_enumeration",
                        title=f"{platform_name} Account Not Found",
                        snippet_or_excerpt=f"No account associated with {masked_phone} on {domain_clean}.",
                        raw_data={
                            "platform": platform_name,
                            "domain": domain_clean,
                            "status": "not_registered",
                        },
                        normalized_fields={
                            "platform": platform_name,
                            "domain": domain_clean,
                            "account_registered": False,
                        },
                        confidence="low",
                        limitations=["No public registration found at time of inquiry."],
                    )
                    evidence_items.append(ev)

                elif sym == "x":
                    ev = OSINTEvidenceData(
                        source_url=f"https://{domain_clean}",
                        source_domain=domain_clean,
                        source_type="social_profile_enumeration",
                        title=f"{platform_name} Probe Rate Limited / Inconclusive",
                        snippet_or_excerpt=f"Request to {domain_clean} was rate limited or blocked during scan.",
                        raw_data={
                            "platform": platform_name,
                            "domain": domain_clean,
                            "status": "rate_limited",
                        },
                        normalized_fields={
                            "platform": platform_name,
                            "domain": domain_clean,
                            "account_registered": None,
                        },
                        confidence="low",
                        limitations=["Platform endpoint returned a rate limit or anti-bot challenge."],
                    )
                    evidence_items.append(ev)

            # In case no standard lines matched, provide a fallback observation
            if not evidence_items:
                ev = OSINTEvidenceData(
                    source_url="https://github.com/megadose/ignorant",
                    source_domain="github.com",
                    source_type="social_profile_enumeration",
                    title="Ignorant Scan Completed (No Definitive Matches)",
                    snippet_or_excerpt=f"Ignorant completed scan for {masked_phone} with no confirmed account linkages.",
                    raw_data={"output": stdout_str[:500]},
                    normalized_fields={"status": "no_findings"},
                    confidence="low",
                )
                evidence_items.append(ev)

            set_osint_cached_response(
                cache_key,
                self.metadata.name,
                {"evidence_items": [item.model_dump() for item in evidence_items]},
            )

            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="success",
                input_type="phone",
                input_value=raw_val,
                evidence_items=evidence_items,
                disclaimer=_DISCLAIMER,
            )

        except Exception as e:
            logger.error("Ignorant execution error: %s", e)
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="phone",
                input_value=raw_val,
                error_message=f"Ignorant tool execution failure: {str(e)[:200]}",
                disclaimer=_DISCLAIMER,
            )

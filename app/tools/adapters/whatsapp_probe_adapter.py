"""
WhatsApp Public Web Presence Probe Adapter.

Passively probes public WhatsApp endpoint (https://api.whatsapp.com/send/?phone=...)
to verify if a phone number is registered on WhatsApp, and generates direct communication leads.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

import httpx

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
    "WhatsApp web presence indicates that a telephone number is provisioned for WhatsApp messaging. "
    "This does not establish the subscriber's legal identity, actual location, or account ownership."
)

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def _clean_phone_digits(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    # Common India prefix normalization if missing country code
    if len(digits) == 10 and digits[0] in "6789":
        digits = f"91{digits}"
    elif len(digits) == 11 and digits.startswith("0") and digits[1] in "6789":
        digits = f"91{digits[1:]}"
    return digits


class WhatsAppProbeAdapter(OSINTToolProvider):
    """
    Adapter to verify WhatsApp messaging availability for a phone number.
    """

    metadata = OSINTToolMetadata(
        name="whatsapp_probe",
        display_name="WhatsApp Web Presence & Messaging Probe",
        description="Checks public WhatsApp web gateway to verify if a telephone number has active WhatsApp messaging capability.",
        supported_inputs=["phone"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=30,
        default_cache_ttl=86400,
        terms_url="https://www.whatsapp.com/legal/",
        privacy_notes="Queries public WhatsApp click-to-chat gateway without transmitting messages or accessing private chats.",
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        return getattr(settings, "ENABLE_WHATSAPP_PROBE", True)

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()
        digits = _clean_phone_digits(raw_val)

        if len(digits) < 7:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type="phone",
                input_value=raw_val,
                error_message=f"Phone number '{raw_val}' is too short for WhatsApp lookup.",
                disclaimer=_DISCLAIMER,
            )

        if not getattr(settings, "ENABLE_WHATSAPP_PROBE", True):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="disabled",
                input_type="phone",
                input_value=raw_val,
                error_message="WhatsApp probe is disabled in configuration.",
                disclaimer=_DISCLAIMER,
            )

        masked_phone = mask_phone_number(f"+{digits}")
        cache_key = f"whatsapp_probe:{hashlib.sha256(digits.encode()).hexdigest()[:16]}"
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
        target_url = f"https://api.whatsapp.com/send/?phone={digits}"
        direct_chat_url = f"https://wa.me/{digits}"

        timeout_sec = getattr(settings, "WHATSAPP_PROBE_TIMEOUT_SECONDS", 12.0)

        try:
            async with httpx.AsyncClient(headers=_HEADERS, follow_redirects=True, timeout=timeout_sec) as client:
                resp = await client.get(target_url)

            body = resp.text
            is_invalid = "Phone number shared via url is invalid" in body
            has_chat = not is_invalid and any(
                k in body
                for k in [
                    "action__button",
                    "send_action__button",
                    "Chat on WhatsApp",
                    "Continue to Chat",
                    "chat-btn",
                ]
            )

            # Check if formatted phone number appeared in heading
            # (WhatsApp formats international numbers e.g. "+91 99688 74212")
            phone_header_match = re.search(r"Chat on WhatsApp with\s+([+\d\s]+)", body)
            formatted_lead = phone_header_match.group(1).strip() if phone_header_match else f"+{digits}"

            evidence_items = []
            if has_chat:
                ev = OSINTEvidenceData(
                    source_url=direct_chat_url,
                    source_domain="whatsapp.com",
                    source_type="social_messaging",
                    title=f"WhatsApp Active: {formatted_lead}",
                    snippet_or_excerpt=(
                        f"Active WhatsApp messaging verified for {masked_phone} ({formatted_lead}). "
                        f"Direct communication endpoint: {direct_chat_url}"
                    ),
                    raw_data={
                        "platform": "WhatsApp",
                        "status": "active",
                        "formatted_phone": formatted_lead,
                        "direct_url": direct_chat_url,
                        "probe_url": target_url,
                    },
                    normalized_fields={
                        "messaging_app": "WhatsApp",
                        "account_active": True,
                        "direct_link": direct_chat_url,
                        "formatted_number": formatted_lead,
                    },
                    confidence="high",
                    limitations=[
                        "Indicates active WhatsApp registration only; does not provide subscriber KYC or owner identity.",
                        "Direct chat link can be verified via official WhatsApp client.",
                    ],
                )
                evidence_items.append(ev)
            else:
                ev = OSINTEvidenceData(
                    source_url=target_url,
                    source_domain="whatsapp.com",
                    source_type="social_messaging",
                    title=f"WhatsApp Not Found / Inactive: {masked_phone}",
                    snippet_or_excerpt=f"No active public WhatsApp endpoint detected for {masked_phone}.",
                    raw_data={"platform": "WhatsApp", "status": "inactive"},
                    normalized_fields={"messaging_app": "WhatsApp", "account_active": False},
                    confidence="low",
                    limitations=["Target number may be unregistered or has disabled public click-to-chat."],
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

        except httpx.TimeoutException:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="timeout",
                input_type="phone",
                input_value=raw_val,
                error_message=f"WhatsApp probe timed out after {timeout_sec}s.",
                disclaimer=_DISCLAIMER,
            )
        except Exception as e:
            logger.warning("WhatsApp probe error: %s", e)
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="phone",
                input_value=raw_val,
                error_message=f"WhatsApp probe network error: {str(e)[:200]}",
                disclaimer=_DISCLAIMER,
            )

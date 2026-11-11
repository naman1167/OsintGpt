"""
Gravatar Profile & Avatar Intelligence Adapter.

Queries Gravatar's public API using the MD5 cryptographic hash of an email address:
- Extracts confirmed display name and real name
- Discovers user avatar photos
- Harvests user location, personal bio, and linked verified accounts
  (e.g. WordPress, Tumblr, GitHub, Twitter)
- 100% passive, zero credentials required.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import logging
import re
from typing import Any

import httpx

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
    "Gravatar profile metadata is retrieved from publicly published Gravatar / Automattic "
    "profiles matching the cryptographic hash of the email address."
)

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "application/json",
}


class GravatarAdapter(OSINTToolProvider):
    """Gravatar email avatar, display name, and linked profile recon."""

    metadata = OSINTToolMetadata(
        name="gravatar_probe",
        display_name="Gravatar Profile & Avatar Recon",
        description="Query Gravatar public identity registry via email MD5 hash for real name, avatar, and linked accounts.",
        supported_inputs=["email"],
        risk_level="low",
        requires_network=True,
        required_api_keys=[],
        rate_limit_per_minute=60,
        default_cache_ttl=86400,
        terms_url="https://gravatar.com/site/terms-of-service",
        privacy_notes="Computes local MD5 hash of email and checks public Gravatar endpoint without sending raw email in cleartext.",
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        email = tool_input.value.strip().lower()
        if "@" not in email:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=tool_input.value,
                error_message="Valid email address required.",
                disclaimer=_DISCLAIMER,
            )

        md5_hash = hashlib.md5(email.encode("utf-8")).hexdigest()
        cache_key = f"gravatar:{md5_hash}"
        cached = get_osint_cached_response(cache_key, self.metadata.default_cache_ttl)

        if cached is not None:
            data = cached
        else:
            data = await self._query_gravatar(md5_hash)
            set_osint_cached_response(cache_key, self.metadata.name, data)
            log_osint_usage(self.metadata.name)

        if not data.get("found"):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="partial",
                input_type=tool_input.input_type,
                input_value=email,
                error_message=f"No public Gravatar identity profile registered for email hash {md5_hash[:10]}...",
                evidence_items=[],
                disclaimer=_DISCLAIMER,
            )

        evidence_items: list[OSINTEvidenceData] = []
        entry = data.get("entry", {})

        display_name = entry.get("displayName") or entry.get("preferredUsername")
        about_me = entry.get("aboutMe")
        location = entry.get("currentLocation")
        profile_url = entry.get("profileUrl") or f"https://gravatar.com/{md5_hash}"
        avatar_url = f"https://www.gravatar.com/avatar/{md5_hash}?s=400"
        accounts = entry.get("accounts", [])

        account_names = [a.get("domain") or a.get("shortname") for a in accounts if isinstance(a, dict)]
        acc_str = ", ".join(filter(None, account_names))

        snip = (
            f"Gravatar verified profile for '{email}'. "
            f"Display Name: {display_name or 'N/A'} | Location: {location or 'N/A'} | "
            f"Linked Accounts: {acc_str or 'None'}. "
            f"Avatar URL: {avatar_url}"
        )

        payload_dict = {
            "email": email,
            "display_name": display_name,
            "about_me": about_me,
            "location": location,
            "avatar_url": avatar_url,
            "accounts": accounts,
            "profile_url": profile_url,
        }
        evidence_items.append(
            OSINTEvidenceData(
                source_type="gravatar_profile",
                source_domain="gravatar.com",
                source_url=profile_url,
                title=f"Gravatar Identity: {display_name or email}",
                snippet_or_excerpt=snip,
                confidence="high",
                raw_data=payload_dict,
                normalized_fields={
                    "display_name": display_name,
                    "location": location,
                    "avatar_url": avatar_url,
                    "linked_accounts": account_names,
                },
            )
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status="success",
            input_type=tool_input.input_type,
            input_value=email,
            evidence_items=evidence_items,
            disclaimer=_DISCLAIMER,
        )

    async def _query_gravatar(self, md5_hash: str) -> dict[str, Any]:
        """Check Gravatar JSON profile and avatar existence."""
        result: dict[str, Any] = {"found": False, "entry": {}}
        json_url = f"https://www.gravatar.com/{md5_hash}.json"

        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:
            try:
                res = await client.get(json_url, headers=_HEADERS)
                if res.status_code == 200:
                    d = res.json()
                    entries = d.get("entry", [])
                    if entries:
                        result["found"] = True
                        result["entry"] = entries[0]
                        return result

                # Check avatar existence via HTTP HEAD
                avatar_url = f"https://www.gravatar.com/avatar/{md5_hash}?d=404"
                av_res = await client.head(avatar_url)
                if av_res.status_code == 200:
                    result["found"] = True
                    result["entry"] = {"displayName": None, "avatarUrl": avatar_url}
            except Exception as e:
                logger.debug("Gravatar query failed for %s: %s", md5_hash, e)

        return result

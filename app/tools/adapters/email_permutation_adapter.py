"""
Email Permutation Generator Adapter.

Given a display name (e.g. "Naman Sethi") extracted from a profile,
generates high-probability email address permutations and produces
structured evidence with manual verification links.

Permutation patterns:
  firstname.lastname@domain
  firstnamelastname@domain
  f.lastname@domain
  flastname@domain
  firstname@domain
  firstname_lastname@domain

Target domains: gmail.com, outlook.com, yahoo.com, protonmail.com, hotmail.com

SAFETY:
  - Completely local / offline — zero network requests
  - Does NOT verify emails via any SMTP or API
  - Generates investigative leads only — not confirmed addresses
  - Does not store or transmit generated permutations externally
"""

from __future__ import annotations

import re
from typing import Any

from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

_DISCLAIMER = (
    "Generated email permutations are statistical guesses based on naming conventions. "
    "They are NOT verified and do NOT confirm that any email address exists or belongs to this target."
)

_TARGET_DOMAINS = [
    "gmail.com",
    "outlook.com",
    "yahoo.com",
    "protonmail.com",
    "hotmail.com",
    "icloud.com",
]

_HIBP_LINK = "https://haveibeenpwned.com/account/{email}"
_GOOGLE_DORK = "https://www.google.com/search?q=%22{email}%22"


def _clean_name_part(s: str) -> str:
    """Strips non-alphanumeric chars and lowercases."""
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _generate_permutations(display_name: str, domains: list[str]) -> list[dict[str, str]]:
    """
    Splits display_name into parts and generates email permutations.
    Returns list of {email, pattern, hibp_link, dork_link}.
    """
    parts = [p for p in re.split(r"[\s_.\-]+", display_name.strip()) if p]
    if not parts:
        return []

    clean = [_clean_name_part(p) for p in parts]
    clean = [c for c in clean if c]

    if len(clean) == 0:
        return []

    first = clean[0]
    last = clean[-1] if len(clean) > 1 else ""
    f_initial = first[0] if first else ""
    l_initial = last[0] if last else ""

    patterns: list[tuple[str, str]] = []

    if first and last:
        patterns = [
            (f"{first}.{last}", "firstname.lastname"),
            (f"{first}{last}", "firstnamelastname"),
            (f"{f_initial}.{last}", "f.lastname"),
            (f"{f_initial}{last}", "flastname"),
            (f"{first}_{last}", "firstname_lastname"),
            (f"{first}", "firstname"),
            (f"{last}.{first}", "lastname.firstname"),
        ]
    else:
        patterns = [
            (first, "username_only"),
        ]

    permutations: list[dict[str, str]] = []
    seen: set[str] = set()

    for local_part, pattern_name in patterns:
        for domain in domains[:4]:  # top 4 domains to keep it manageable
            email = f"{local_part}@{domain}"
            if email not in seen:
                seen.add(email)
                permutations.append({
                    "email": email,
                    "pattern": pattern_name,
                    "domain": domain,
                    "hibp_check_url": _HIBP_LINK.format(email=email),
                    "google_dork_url": _GOOGLE_DORK.format(email=email.replace("@", "%40")),
                })

    return permutations


class EmailPermutationAdapter(OSINTToolProvider):
    """
    Generates email address permutations from a display name.
    Completely local/offline — produces investigation leads with
    manual HIBP and Google dork verification links.
    """

    metadata = OSINTToolMetadata(
        name="email_permutation",
        display_name="Email Permutation Generator",
        description=(
            "Generates high-probability email permutations from a display name "
            "using standard naming conventions. Produces manual verification links "
            "for HIBP and Google dorking. Completely local — zero network requests."
        ),
        supported_inputs=["display_name", "note"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=60,
        default_cache_ttl=0,
        terms_url="",
        privacy_notes="Completely local. No external requests. No email addresses are transmitted.",
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        if not raw_val or len(raw_val) < 3:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message="Display name too short to generate permutations.",
                disclaimer=_DISCLAIMER,
            )

        permutations = _generate_permutations(raw_val, _TARGET_DOMAINS)

        if not permutations:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="partial",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message=f"Could not extract name parts from '{raw_val}'.",
                evidence_items=[],
                disclaimer=_DISCLAIMER,
            )

        evidence_items: list[OSINTEvidenceData] = []
        for perm in permutations:
            ev = OSINTEvidenceData(
                source_url=perm["hibp_check_url"],
                source_domain="local_permutation",
                source_type="email_permutation_lead",
                title=f"Email lead: {perm['email']}",
                snippet_or_excerpt=(
                    f"Generated via pattern '{perm['pattern']}' from display name '{raw_val}'.\n"
                    f"HIBP check: {perm['hibp_check_url']}\n"
                    f"Google dork: {perm['google_dork_url']}"
                ),
                raw_data=perm,
                confidence="low",
                limitations=[_DISCLAIMER],
            )
            evidence_items.append(ev)

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status="success",
            input_type=tool_input.input_type,
            input_value=raw_val,
            evidence_items=evidence_items,
            disclaimer=_DISCLAIMER,
            normalized_data={
                "display_name": raw_val,
                "permutations": permutations,
                "count": len(permutations),
            },
        )

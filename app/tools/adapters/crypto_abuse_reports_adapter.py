"""
Crypto Abuse Reports — Reference-Only Catalogue Stub.

This module is CATALOGUE-ONLY. No live API calls are made.

BitcoinAbuse (https://www.bitcoinabuse.com/) and Chainabuse (https://www.chainabuse.com/)
are community-maintained scam reporting platforms.

POLICY: No current official read-only API terms, quota, data-handling policy,
or independent verification has been completed for automated live queries.
The adapter therefore returns `manual_action_required` on every call, directing
the investigator to manually review the reference sites.

MANDATORY CAVEAT: Scam reports on these platforms represent unverified crowdsourced
submissions. They do not constitute legal proof, do not verify the operator's identity,
and do not prove that an address owner committed fraud.
"""

from app.core.crypto_validation import is_private_key_or_seed_phrase
from app.tools.osint_base import (
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

MANUAL_REFERENCE_LINKS = [
    "https://www.bitcoinabuse.com/reports",
    "https://www.chainabuse.com/",
]

_DISCLAIMER = (
    "This is a community/source-reported allegation and is not proof of wallet ownership, "
    "fraud, or criminal conduct. Scam reports represent unverified crowdsourced submissions. "
    "They do not constitute legal proof, do not verify the operator's identity, and do not "
    "prove that an address owner committed fraud. Absence of reports does not confirm safety."
)


class CryptoAbuseReportsAdapter(OSINTToolProvider):
    """
    Reference-only catalogue stub for public crypto abuse and scam report repositories.

    CATALOGUE ONLY — makes zero live network requests.
    Returns manual_action_required, directing investigators to reference sites.
    """

    metadata = OSINTToolMetadata(
        name="crypto_abuse_reports",
        display_name="Public Crypto Abuse & Scam Reports (Reference Only)",
        description=(
            "Reference-only catalogue stub for BitcoinAbuse and Chainabuse. "
            "No automated queries are made. Directs investigators to manually review "
            "official public scam report repositories with non-accusatory framing."
        ),
        supported_inputs=["crypto_address", "crypto"],
        risk_level="medium",
        required_api_keys=[],
        rate_limit_per_minute=0,
        default_cache_ttl=0,
        terms_url="https://www.bitcoinabuse.com/terms",
        privacy_notes=(
            "This adapter makes NO network requests. All queries are manual. "
            "Strictly zero automated report submission or victim PII indexing."
        ),
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        # No network dependency — always structurally healthy
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        # Private material guard — reject immediately before any processing
        is_private, reason = is_private_key_or_seed_phrase(raw_val)
        if is_private:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="private_material_rejected",
                input_type=tool_input.input_type,
                input_value="[REDACTED_PRIVATE_MATERIAL]",
                error_message=f"Private material rejected: {reason}",
                disclaimer=_DISCLAIMER,
            )

        # This adapter is catalogue-only. No live API has been verified.
        # Always return manual_action_required with reference links.
        ref_links_str = " | ".join(MANUAL_REFERENCE_LINKS)
        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="manual_action_required",
            input_type=tool_input.input_type,
            input_value=raw_val,
            evidence_items=[],
            cached=False,
            error_message=(
                "Crypto abuse report sources (BitcoinAbuse, Chainabuse) are catalogue-only. "
                "No automated API queries are made. Please review the following reference sites "
                f"manually: {ref_links_str}"
            ),
            disclaimer=_DISCLAIMER,
        )

"""
Safety tests proving that crypto_abuse_reports is catalogue-only and cannot be
executed automatically via the FraudTrace registry.
"""

import pytest

from app.catalogue.tool_catalogue import get_tool_catalogue
from app.tools.adapters.crypto_abuse_reports_adapter import CryptoAbuseReportsAdapter
from app.tools.osint_base import OSINTToolInput
from app.tools.registry import get_osint_tool_provider


def test_crypto_abuse_reports_not_in_executable_registry() -> None:
    """crypto_abuse_reports must NOT be retrievable from the OSINT adapter registry."""
    adapter = get_osint_tool_provider("crypto_abuse_reports")
    assert adapter is None, (
        "crypto_abuse_reports must not be an executable adapter; "
        "it is catalogue-only and its API terms are unverified."
    )


def test_crypto_abuse_reports_catalogue_entry_is_catalogue_only() -> None:
    """The catalogue entry for crypto_abuse_reports must use catalogue_only integration_type."""
    catalogue = get_tool_catalogue()
    entry = next((e for e in catalogue if e.name == "crypto_abuse_reports"), None)
    assert entry is not None, "crypto_abuse_reports must exist in the tool catalogue."
    assert entry.integration_type == "catalogue_only", (
        f"Expected catalogue_only but got: {entry.integration_type}. "
        "BitcoinAbuse and Chainabuse API terms have not been independently verified."
    )
    assert entry.verification_status == "Catalogue Only", (
        f"Expected 'Catalogue Only' but got: {entry.verification_status}"
    )


@pytest.mark.asyncio
async def test_crypto_abuse_reports_adapter_always_returns_manual_action_required() -> None:
    """
    Calling CryptoAbuseReportsAdapter.execute() directly must always return
    manual_action_required, never success with live evidence_items.
    """
    adapter = CryptoAbuseReportsAdapter()

    # A valid Bitcoin mainnet address
    result = await adapter.execute(
        OSINTToolInput(
            input_type="crypto_address",
            value="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
            user_confirmed=True,
        )
    )
    assert result.status == "manual_action_required", (
        f"Expected manual_action_required but got: {result.status}"
    )
    # Must NOT produce live evidence items
    assert result.evidence_items == [], (
        "crypto_abuse_reports must not return evidence_items; it is catalogue-only."
    )
    # Must provide reference links in the error message
    assert (
        "bitcoinabuse.com" in (result.error_message or "").lower()
        or "chainabuse.com" in (result.error_message or "").lower()
    ), "manual_action_required response must include reference links to manual sources."


@pytest.mark.asyncio
async def test_crypto_abuse_reports_adapter_returns_manual_action_without_confirmation() -> None:
    """manual_action_required is returned regardless of user_confirmed state."""
    adapter = CryptoAbuseReportsAdapter()
    result = await adapter.execute(
        OSINTToolInput(
            input_type="crypto_address",
            value="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
            user_confirmed=False,
        )
    )
    # Still manual_action_required, not confirmation_required — no live API exists
    assert result.status == "manual_action_required"


@pytest.mark.asyncio
async def test_crypto_abuse_reports_adapter_rejects_private_material() -> None:
    """Private key material must be rejected before any reference output."""
    adapter = CryptoAbuseReportsAdapter()
    wif = "5HueCGU8rMjxEXxiPuD5BDku4MkFqeZyd4dZ1jvhTVqvbTLvyTJ"
    result = await adapter.execute(
        OSINTToolInput(input_type="crypto_address", value=wif, user_confirmed=True)
    )
    assert result.status == "private_material_rejected"
    assert result.input_value == "[REDACTED_PRIVATE_MATERIAL]"


def test_crypto_abuse_disclaimer_is_non_accusatory() -> None:
    """The adapter disclaimer must contain the required non-accusatory wording."""
    adapter = CryptoAbuseReportsAdapter()
    disclaimer = adapter.metadata.limitations_disclaimer.lower()
    assert "not proof" in disclaimer, "Disclaimer must state results are not proof."
    assert "not prove" in disclaimer or "does not" in disclaimer, (
        "Disclaimer must explicitly state it does not prove fraud or criminal conduct."
    )

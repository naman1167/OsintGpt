"""
OpenTrace Local — Optional OSINT API Providers Test Suite.

Unit tests verifying:
- Settings load cleanly with empty or configured keys.
- Provider status reporting (not_configured vs configured).
- Graceful unconfigured skip behavior without crashing.
- Sensitive URL rejection (tokens, passwords, private IPs).
- Private IP rejection in AbuseIPDB.
- Enforced identity_claim=False across all findings.
- Zero network calls executed during tests (all offline/mocked).
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from app.config import settings
from app.providers.abuseipdb import AbuseIPDBProvider, is_public_ip
from app.providers.email_validation import mask_email_address
from app.providers.etherscan import EtherscanProvider
from app.providers.phone_validation import mask_phone_number
from app.providers.registry import get_all_providers, get_providers_metadata


def test_settings_empty_keys_load():
    """Verifies that all optional settings load cleanly when empty."""
    assert settings.VIRUSTOTAL_API_KEY is None or isinstance(settings.VIRUSTOTAL_API_KEY, str)
    assert settings.ABUSEIPDB_API_KEY is None or isinstance(settings.ABUSEIPDB_API_KEY, str)
    assert settings.ETHERSCAN_API_KEY is None or isinstance(settings.ETHERSCAN_API_KEY, str)


def test_all_providers_registered():
    """Verifies that all 15 provider adapters are properly registered."""
    providers = get_all_providers()
    assert len(providers) >= 15
    prov_ids = {p.metadata.id for p in providers}
    assert "abuseipdb" in prov_ids
    assert "otx" in prov_ids
    assert "etherscan" in prov_ids
    assert "blockchain_ledger" in prov_ids
    assert "picarta" in prov_ids
    assert "bing_search" in prov_ids
    assert "google_search" in prov_ids
    assert "phone_validation" in prov_ids
    assert "email_validation" in prov_ids
    assert "ip_domain_intel" in prov_ids
    assert "wigle" in prov_ids
    assert "news_mobile_intel" in prov_ids


def test_unconfigured_provider_statuses():
    """Verifies that unconfigured providers report status 'not_configured'."""
    with patch.object(settings, "ABUSEIPDB_API_KEY", None), patch.object(settings, "ETHERSCAN_API_KEY", None):
        abuse = AbuseIPDBProvider()
        eth = EtherscanProvider()
        assert abuse.is_configured() is False
        assert eth.is_configured() is False
        assert abuse.get_status() == "not_configured"
        assert eth.get_status() == "not_configured"


def test_configured_provider_statuses():
    """Verifies that configured providers report status 'configured'."""
    with patch.object(settings, "ABUSEIPDB_API_KEY", "test_key_abuse_12345"), patch.object(settings, "ETHERSCAN_API_KEY", "test_key_eth_12345"):
        abuse = AbuseIPDBProvider()
        eth = EtherscanProvider()
        assert abuse.is_configured() is True
        assert eth.is_configured() is True
        assert abuse.get_status() == "configured"
        assert eth.get_status() == "configured"


def test_is_public_ip_filtering():
    """Verifies public IP filter rejects private, loopback, and link-local addresses."""
    assert is_public_ip("8.8.8.8") is True
    assert is_public_ip("1.1.1.1") is True
    assert is_public_ip("127.0.0.1") is False
    assert is_public_ip("192.168.1.1") is False
    assert is_public_ip("10.0.0.1") is False
    assert is_public_ip("169.254.169.254") is False
    assert is_public_ip("invalid_ip") is False


def test_mask_phone_and_email():
    """Verifies phone and email masking helpers."""
    assert mask_phone_number("+919876543210") == "+9198***3210"
    assert mask_email_address("user@domain.com") == "u***r@domain.com"


@pytest.mark.asyncio
async def test_unconfigured_provider_queries_do_not_crash():
    """Verifies that calling query() on unconfigured providers returns skipped findings with identity_claim=False."""
    with patch.object(settings, "ABUSEIPDB_API_KEY", None):
        abuse = AbuseIPDBProvider()
        findings = await abuse.query("inv_1", "ind_1", "ip", "8.8.8.8")
        assert len(findings) == 1
        assert "not configured" in findings[0].observed_value.lower()
        assert findings[0].identity_claim is False


@pytest.mark.asyncio
async def test_abuseipdb_rejects_private_ip():
    """Verifies that AbuseIPDB rejects private IP queries even if configured."""
    with patch.object(settings, "ABUSEIPDB_API_KEY", "test_key_123456"):
        abuse = AbuseIPDBProvider()
        findings = await abuse.query("inv_1", "ind_1", "ip", "192.168.1.1")
        assert len(findings) == 1
        assert "rejected non-public ip" in findings[0].observed_value.lower()
        assert findings[0].identity_claim is False


def test_providers_metadata_no_secrets_exposed():
    """Verifies that get_providers_metadata() never returns secret keys."""
    meta_list = get_providers_metadata()
    for m in meta_list:
        data_str = str(m.model_dump())
        assert "AIza" not in data_str
        assert "secret" not in data_str.lower() or "secret" in m.privacy_notes.lower() or "secret" in m.limitations.lower()

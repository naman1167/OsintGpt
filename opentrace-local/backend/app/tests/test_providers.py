"""
OpenTrace Local — External Providers Unit Tests (Wayback, VirusTotal, URLScan).
100% mocked HTTP responses.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.config import settings
from app.providers.urlscan import URLScanProvider
from app.providers.virustotal import VirusTotalProvider
from app.providers.wayback import WaybackMachineProvider


@pytest.mark.asyncio
async def test_wayback_provider_snapshot_found() -> None:
    provider = WaybackMachineProvider()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "archived_snapshots": {
            "closest": {
                "available": True,
                "url": "http://web.archive.org/web/20260101000000/https://example.com",
                "timestamp": "20260101000000",
                "status": "200",
            }
        }
    }

    with patch("httpx.AsyncClient.get", AsyncMock(return_value=mock_resp)):
        findings = await provider.query("inv_1", "ind_1", "domain", "example.com")
        assert len(findings) == 1
        f = findings[0]
        assert f.status == "success"
        assert f.confidence_label == "observed"
        assert "20260101000000" in f.observed_value
        assert f.identity_claim is False


@pytest.mark.asyncio
async def test_virustotal_provider_unconfigured() -> None:
    provider = VirusTotalProvider()
    with patch.object(settings, "VIRUSTOTAL_API_KEY", None):
        findings = await provider.query("inv_1", "ind_1", "domain", "suspicious-bank.com")
        assert len(findings) == 1
        assert findings[0].status == "not_configured"


@pytest.mark.asyncio
async def test_virustotal_provider_detection_success() -> None:
    provider = VirusTotalProvider()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "data": {
            "attributes": {
                "last_analysis_stats": {
                    "malicious": 8,
                    "suspicious": 2,
                    "harmless": 50,
                    "undetected": 10,
                },
                "reputation": -50,
            }
        }
    }

    with (
        patch.object(settings, "VIRUSTOTAL_API_KEY", "mock-vt-api-key-12345"),
        patch("httpx.AsyncClient.get", AsyncMock(return_value=mock_resp)),
    ):
        findings = await provider.query("inv_1", "ind_1", "domain", "malicious-phish.com")
        assert len(findings) == 1
        f = findings[0]
        assert f.status == "success"
        assert f.confidence_label == "corroborated"
        assert "8 malicious" in f.observed_value
        assert f.identity_claim is False


@pytest.mark.asyncio
async def test_urlscan_provider_blocks_sensitive_tokens() -> None:
    provider = URLScanProvider()
    # URL containing password reset token should be blocked from public scanner submission
    sensitive_url = "https://target.com/reset_password?token=secret12345"
    findings = await provider.query("inv_1", "ind_1", "url", sensitive_url)
    assert len(findings) == 1
    assert findings[0].status == "disabled"
    assert "Blocked: URL contains sensitive" in findings[0].observed_value


@pytest.mark.asyncio
async def test_urlscan_provider_search_success() -> None:
    provider = URLScanProvider()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "results": [
            {
                "verdicts": {"overall": {"malicious": True, "score": 100}},
                "result": "https://urlscan.io/result/123456/",
                "screenshot": "https://urlscan.io/screenshots/123456.png",
                "task": {"visibility": "public"},
            }
        ]
    }

    with (
        patch.object(settings, "URLSCAN_API_KEY", "mock-urlscan-key-12345"),
        patch("httpx.AsyncClient.get", AsyncMock(return_value=mock_resp)),
    ):
        findings = await provider.query("inv_1", "ind_1", "domain", "phish-site.org")
        assert len(findings) == 1
        f = findings[0]
        assert f.status == "success"
        assert f.confidence_label == "corroborated"
        assert "MALICIOUS" in f.observed_value
        assert "public" in f.observed_value
        assert f.identity_claim is False

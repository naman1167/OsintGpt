"""OpenTrace Local — Photon Adapter Tests (Mocked)."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.photon import PhotonAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_photon_disabled_by_default():
    adapter = PhotonAdapter()
    with patch("app.local_tools.photon.settings") as s:
        s.PHOTON_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "url", "https://example.com")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_photon_parse_crawled_urls():
    adapter = PhotonAdapter()
    sample_stdout = """
    [+] Crawling target...
    https://example.com/about
    https://example.com/contact
    https://example.com/login
    contact@example.com
    """
    mock_res = SubprocessResult(
        command="photon", args=["-u", "https://example.com"], exit_code=0,
        stdout=sample_stdout, stderr="", duration_seconds=1.1
    )
    with (
        patch("app.local_tools.photon.settings") as s,
        patch.object(PhotonAdapter, "is_installed", return_value=True),
        patch("app.local_tools.photon.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.PHOTON_ENABLED = True
        s.CRAWLER_MAX_DEPTH = 2
        s.CRAWLER_MAX_PAGES = 50
        s.DOMAIN_TOOL_RESULT_CAP = 100
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "url", "https://example.com")

    urls = [f for f in findings if f.status == "success"]
    assert len(urls) >= 3
    assert all(f.identity_claim is False for f in findings)

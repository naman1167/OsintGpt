"""OpenTrace Local — theHarvester Adapter Tests (Mocked)."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.theharvester import TheHarvesterAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_theharvester_disabled_by_default():
    adapter = TheHarvesterAdapter()
    with patch("app.local_tools.theharvester.settings") as s:
        s.THEHARVESTER_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_theharvester_parse_emails_and_hosts():
    adapter = TheHarvesterAdapter()
    sample_stdout = """
    [*] Target: example.com
    [*] Searching Bing...
    [+] Emails found:
    admin@example.com
    contact@example.com
    [+] Hosts found:
    api.example.com
    mail.example.com
    """
    mock_res = SubprocessResult(
        command="theharvester", args=["-d", "example.com"], exit_code=0,
        stdout=sample_stdout, stderr="", duration_seconds=1.5
    )
    with (
        patch("app.local_tools.theharvester.settings") as s,
        patch.object(TheHarvesterAdapter, "is_installed", return_value=True),
        patch("app.local_tools.theharvester.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.THEHARVESTER_ENABLED = True
        s.MAX_FINDINGS_PER_PROVIDER = 25
        s.DOMAIN_TOOL_RESULT_CAP = 100
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")

    emails = [f for f in findings if f.data.get("type") == "email"]
    hosts = [f for f in findings if f.data.get("type") == "hostname"]
    assert len(emails) >= 2
    assert len(hosts) >= 2
    assert all(f.identity_claim is False for f in findings)

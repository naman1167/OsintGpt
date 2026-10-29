"""OpenTrace Local — Amass Adapter Tests (Mocked)."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.amass import AmassAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_amass_disabled_by_default():
    adapter = AmassAdapter()
    with patch("app.local_tools.amass.settings") as s:
        s.AMASS_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_amass_parse_subdomains():
    adapter = AmassAdapter()
    sample_stdout = """
    sub1.example.com
    sub2.example.com
    admin.example.com
    unrelated.other.com
    """
    mock_res = SubprocessResult(
        command="amass", args=["enum", "-passive"], exit_code=0,
        stdout=sample_stdout, stderr="", duration_seconds=1.8
    )
    with (
        patch("app.local_tools.amass.settings") as s,
        patch.object(AmassAdapter, "is_installed", return_value=True),
        patch("app.local_tools.amass.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.AMASS_ENABLED = True
        s.DOMAIN_TOOL_RESULT_CAP = 100
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")

    assert len(findings) == 3
    assert all(f.identity_claim is False for f in findings)
    assert all("example.com" in f.observed_value for f in findings)

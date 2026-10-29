"""OpenTrace Local — Subfinder Adapter Tests (Mocked)."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.subfinder import SubfinderAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_subfinder_disabled_by_default():
    adapter = SubfinderAdapter()
    with patch("app.local_tools.subfinder.settings") as s:
        s.SUBFINDER_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_subfinder_parse_subdomains():
    adapter = SubfinderAdapter()
    sample_stdout = """
    api.example.com
    dev.example.com
    staging.example.com
    """
    mock_res = SubprocessResult(
        command="subfinder", args=["-d", "example.com"], exit_code=0,
        stdout=sample_stdout, stderr="", duration_seconds=1.0
    )
    with (
        patch("app.local_tools.subfinder.settings") as s,
        patch.object(SubfinderAdapter, "is_installed", return_value=True),
        patch("app.local_tools.subfinder.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.SUBFINDER_ENABLED = True
        s.DOMAIN_TOOL_RESULT_CAP = 100
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")

    assert len(findings) == 3
    assert all(f.identity_claim is False for f in findings)
    assert all(f.status == "success" for f in findings)

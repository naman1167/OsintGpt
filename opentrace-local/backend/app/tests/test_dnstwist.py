"""OpenTrace Local — DNSTwist Adapter Tests (Mocked)."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.dnstwist import DNSTwistAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_dnstwist_disabled_by_default():
    adapter = DNSTwistAdapter()
    with patch("app.local_tools.dnstwist.settings") as s:
        s.DNSTWIST_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_dnstwist_parse_active_lookalikes():
    adapter = DNSTwistAdapter()
    sample_json = [
        {"fuzzer": "original", "domain-name": "example.com", "dns-a": ["93.184.216.34"]},
        {"fuzzer": "addition", "domain-name": "examples.com", "dns-a": ["1.2.3.4"]},
        {"fuzzer": "homoglyph", "domain-name": "examp1e.com", "dns-a": []}, # Inactive - should be skipped
    ]
    mock_res = SubprocessResult(
        command="dnstwist", args=["example.com"], exit_code=0,
        stdout=json.dumps(sample_json), stderr="", duration_seconds=1.0
    )
    with (
        patch("app.local_tools.dnstwist.settings") as s,
        patch.object(DNSTwistAdapter, "is_installed", return_value=True),
        patch("app.local_tools.dnstwist.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.DNSTWIST_ENABLED = True
        s.DOMAIN_TOOL_RESULT_CAP = 100
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")

    # Only active lookalike 'examples.com' should be returned (original skipped, inactive skipped)
    assert len(findings) == 1
    assert findings[0].status == "success"
    assert "examples.com" in findings[0].observed_value
    assert findings[0].identity_claim is False

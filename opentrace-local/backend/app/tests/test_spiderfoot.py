"""OpenTrace Local — SpiderFoot Adapter Tests (Mocked)."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.spiderfoot import SpiderFootAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_spiderfoot_disabled_by_default():
    adapter = SpiderFootAdapter()
    with patch("app.local_tools.spiderfoot.settings") as s:
        s.SPIDERFOOT_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_spiderfoot_parse_safe_events():
    adapter = SpiderFootAdapter()
    sample_json = [
        {"module": "sfp_whois", "type": "DOMAIN_REGISTRAR", "data": "MarkMonitor Inc.", "source": "https://whois.example.com"},
        {"module": "sfp_crtsh", "type": "CERTIFICATE_SUBJECT", "data": "mail.example.com", "source": "https://crt.sh"},
    ]
    mock_res = SubprocessResult(
        command="spiderfoot", args=["-s", "example.com"], exit_code=0,
        stdout=json.dumps(sample_json), stderr="", duration_seconds=2.0
    )
    with (
        patch("app.local_tools.spiderfoot.settings") as s,
        patch.object(SpiderFootAdapter, "is_installed", return_value=True),
        patch("app.local_tools.spiderfoot.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.SPIDERFOOT_ENABLED = True
        s.DOMAIN_TOOL_RESULT_CAP = 100
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")

    assert len(findings) == 2
    assert all(f.identity_claim is False for f in findings)
    assert any("MarkMonitor" in f.observed_value for f in findings)

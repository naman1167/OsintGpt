"""OpenTrace Local — Wappalyzer Adapter Tests (Mocked)."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.wappalyzer import WappalyzerAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_wappalyzer_disabled_by_default():
    adapter = WappalyzerAdapter()
    with patch("app.local_tools.wappalyzer.settings") as s:
        s.WAPPALYZER_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "url", "https://example.com")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_wappalyzer_parse_output():
    adapter = WappalyzerAdapter()
    sample_json = {
        "technologies": [
            {"slug": "react", "name": "React", "confidence": 100},
            {"slug": "nextjs", "name": "Next.js", "confidence": 100},
        ]
    }
    mock_res = SubprocessResult(
        command="wappalyzer", args=["https://example.com"], exit_code=0,
        stdout=json.dumps(sample_json), stderr="", duration_seconds=0.9
    )
    with (
        patch("app.local_tools.wappalyzer.settings") as s,
        patch.object(WappalyzerAdapter, "is_installed", return_value=True),
        patch("app.local_tools.wappalyzer.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.WAPPALYZER_ENABLED = True
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "url", "https://example.com")

    assert len(findings) == 1
    assert findings[0].status == "success"
    assert "React" in findings[0].observed_value
    assert findings[0].identity_claim is False

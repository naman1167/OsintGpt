"""OpenTrace Local — HTTPX Adapter Tests (Mocked)."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.httpx_tool import HTTPXAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_httpx_disabled_by_default():
    adapter = HTTPXAdapter()
    with patch("app.local_tools.httpx_tool.settings") as s:
        s.HTTPX_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "url", "https://example.com")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_httpx_parse_json_lines():
    adapter = HTTPXAdapter()
    sample_json_line = json.dumps({
        "url": "https://example.com",
        "status_code": 200,
        "title": "Example Domain",
        "webserver": "ECS (dcb/7EA3)",
        "content_type": "text/html; charset=UTF-8",
        "tech": ["Cloudflare", "HTTP/2"],
    })
    mock_res = SubprocessResult(
        command="httpx", args=["-u", "https://example.com"], exit_code=0,
        stdout=sample_json_line + "\n", stderr="", duration_seconds=0.7
    )
    with (
        patch("app.local_tools.httpx_tool.settings") as s,
        patch.object(HTTPXAdapter, "is_installed", return_value=True),
        patch("app.local_tools.httpx_tool.is_ssrf_safe", return_value=True),
        patch("app.local_tools.httpx_tool.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.HTTPX_ENABLED = True
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "url", "https://example.com")

    assert len(findings) == 1
    assert findings[0].status == "success"
    assert "Example Domain" in findings[0].observed_value
    assert findings[0].identity_claim is False

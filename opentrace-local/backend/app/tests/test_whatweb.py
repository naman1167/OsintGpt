"""OpenTrace Local — WhatWeb Adapter Tests (Mocked)."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.whatweb import WhatWebAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_whatweb_disabled_by_default():
    adapter = WhatWebAdapter()
    with patch("app.local_tools.whatweb.settings") as s:
        s.WHATWEB_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "url", "https://example.com")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_whatweb_parse_json():
    adapter = WhatWebAdapter()
    sample_json = [
        {
            "target": "https://example.com",
            "http_status": 200,
            "plugins": {
                "HTTPServer": {"string": ["nginx/1.18.0"]},
                "Bootstrap": {"version": ["5.1.3"]},
                "HTML5": {},
            },
        }
    ]
    mock_res = SubprocessResult(
        command="whatweb", args=["https://example.com"], exit_code=0,
        stdout=json.dumps(sample_json), stderr="", duration_seconds=0.8
    )
    with (
        patch("app.local_tools.whatweb.settings") as s,
        patch.object(WhatWebAdapter, "is_installed", return_value=True),
        patch("app.local_tools.whatweb.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.WHATWEB_ENABLED = True
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "url", "https://example.com")

    assert len(findings) == 1
    assert findings[0].status == "success"
    assert "HTTPServer" in findings[0].observed_value
    assert findings[0].identity_claim is False

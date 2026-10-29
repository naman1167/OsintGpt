"""OpenTrace Local — Holehe Adapter Tests (Mocked)."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.holehe import HoleheAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_holehe_disabled_by_default():
    adapter = HoleheAdapter()
    with patch("app.local_tools.holehe.settings") as s:
        s.HOLEHE_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "email", "test@example.com")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_holehe_invalid_email_format():
    adapter = HoleheAdapter()
    with (
        patch("app.local_tools.holehe.settings") as s,
        patch.object(HoleheAdapter, "is_installed", return_value=True),
    ):
        s.HOLEHE_ENABLED = True
        findings = await adapter.run("inv_1", "ind_1", "email", "not-an-email")
    assert findings[0].status == "error"
    assert "Invalid email format" in findings[0].observed_value
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_holehe_success_detection():
    adapter = HoleheAdapter()
    sample_json = [
        {"name": "github", "exists": True, "emailrecovery": None},
        {"name": "twitter", "exists": False, "emailrecovery": None},
    ]
    mock_res = SubprocessResult(
        command="holehe", args=["test@example.com", "--json", "--no-color"],
        exit_code=0, stdout=json.dumps(sample_json), stderr="", duration_seconds=1.2
    )
    with (
        patch("app.local_tools.holehe.settings") as s,
        patch.object(HoleheAdapter, "is_installed", return_value=True),
        patch("app.local_tools.holehe.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.HOLEHE_ENABLED = True
        s.MAX_FINDINGS_PER_PROVIDER = 25
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "email", "test@example.com")

    assert len(findings) == 1
    assert findings[0].status == "success"
    assert "github" in findings[0].observed_value.lower()
    assert findings[0].confidence_label == "possible_lead"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_holehe_rate_limit_detection():
    adapter = HoleheAdapter()
    mock_res = SubprocessResult(
        command="holehe", args=["test@example.com", "--json", "--no-color"],
        exit_code=0, stdout="Rate limit exceeded on provider", stderr="", duration_seconds=0.5
    )
    with (
        patch("app.local_tools.holehe.settings") as s,
        patch.object(HoleheAdapter, "is_installed", return_value=True),
        patch("app.local_tools.holehe.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.HOLEHE_ENABLED = True
        s.MAX_FINDINGS_PER_PROVIDER = 25
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "email", "test@example.com")

    assert findings[0].status == "rate_limited"
    assert findings[0].identity_claim is False

"""OpenTrace Local — Metagoofil Adapter Tests (Mocked)."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.metagoofil import MetagoofilAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_metagoofil_disabled_by_default():
    adapter = MetagoofilAdapter()
    with patch("app.local_tools.metagoofil.settings") as s:
        s.METAGOOFIL_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_metagoofil_parse_documents_and_redact():
    adapter = MetagoofilAdapter()
    sample_stdout = """
    http://example.com/files/report_contact_john_doe@example.com.pdf
    http://example.com/files/annual_review.pdf
    """
    mock_res = SubprocessResult(
        command="metagoofil", args=["-d", "example.com"], exit_code=0,
        stdout=sample_stdout, stderr="", duration_seconds=1.2
    )
    with (
        patch("app.local_tools.metagoofil.settings") as s,
        patch.object(MetagoofilAdapter, "is_installed", return_value=True),
        patch("app.local_tools.metagoofil.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.METAGOOFIL_ENABLED = True
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")

    assert len(findings) >= 1
    # Check that any email in URL/filename is redacted
    all_observed = " ".join(f.observed_value for f in findings)
    assert "john_doe@example.com" not in all_observed
    assert all(f.identity_claim is False for f in findings)

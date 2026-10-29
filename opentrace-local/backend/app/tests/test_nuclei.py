"""OpenTrace Local — Nuclei Adapter Tests (Mocked)."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.nuclei import NucleiAdapter
from app.security.subprocess_runner import SubprocessResult


@pytest.mark.asyncio
async def test_nuclei_personal_input_hard_block():
    adapter = NucleiAdapter()
    for personal_type in ["username", "email", "phone", "upi_vpa"]:
        findings = await adapter.run("inv_1", "ind_1", personal_type, "target_val")
        assert findings[0].status == "disabled"
        assert "not applicable" in findings[0].confidence_reason.lower()
        assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_nuclei_domain_disabled_by_default():
    adapter = NucleiAdapter()
    with patch("app.local_tools.nuclei.settings") as s:
        s.NUCLEI_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")
    assert findings[0].status == "disabled"
    assert "authorization declaration" in findings[0].observed_value.lower()
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_nuclei_info_low_severity_filtering():
    adapter = NucleiAdapter()
    sample_json_line_info = json.dumps({
        "template-id": "tech-detect",
        "matched-at": "https://example.com",
        "info": {"name": "Tech Detect", "severity": "info"}
    })
    sample_json_line_high = json.dumps({
        "template-id": "high-vuln",
        "matched-at": "https://example.com",
        "info": {"name": "High Vuln (Should be ignored by adapter)", "severity": "high"}
    })
    mock_res = SubprocessResult(
        command="nuclei", args=["-u", "https://example.com"], exit_code=0,
        stdout=f"{sample_json_line_info}\n{sample_json_line_high}\n", stderr="", duration_seconds=1.2
    )
    with (
        patch("app.local_tools.nuclei.settings") as s,
        patch.object(NucleiAdapter, "is_installed", return_value=True),
        patch("app.security.subprocess_runner.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        s.NUCLEI_ENABLED = True
        s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")

    # Only info severity should be parsed/returned
    assert len(findings) == 1
    assert findings[0].data.get("severity") == "info"
    assert findings[0].identity_claim is False

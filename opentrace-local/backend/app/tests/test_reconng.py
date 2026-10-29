"""OpenTrace Local — Recon-ng Adapter Tests (Mocked)."""
from __future__ import annotations

from unittest.mock import patch

import pytest

from app.local_tools.reconng import ReconNgAdapter


@pytest.mark.asyncio
async def test_reconng_disabled_by_default():
    adapter = ReconNgAdapter()
    with patch("app.local_tools.reconng.settings") as s:
        s.RECONNG_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "domain", "example.com")
    assert findings[0].status == "disabled"
    assert "passive allowlisted modules" in findings[0].observed_value
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_reconng_metadata_restricted_modules():
    adapter = ReconNgAdapter()
    meta = adapter.metadata
    assert meta.id == "reconng"
    assert not meta.enabled_by_default
    assert "Restricted passive module allowlist" in meta.privacy_notes

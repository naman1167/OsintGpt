"""OpenTrace Local — TorBot Adapter Tests (Mocked)."""
from __future__ import annotations

import pytest

from app.local_tools.torbot import TorBotAdapter


@pytest.mark.asyncio
async def test_torbot_always_disabled_by_default():
    adapter = TorBotAdapter()
    findings = await adapter.run("inv_1", "ind_1", "url", "http://example.onion")
    assert findings[0].status == "disabled"
    assert "Tor daemon" in findings[0].observed_value
    assert findings[0].identity_claim is False
    assert adapter.get_status() == "disabled"

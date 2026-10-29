"""
Unit tests for SafeDorkSearchAdapter.
"""

import pytest

from app.config import settings
from app.tools.adapters.safe_dork_search_adapter import SafeDorkSearchAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.mark.asyncio
async def test_safe_dork_adapter_successful_execution(monkeypatch: pytest.MonkeyPatch) -> None:
    # Set search provider to mock
    monkeypatch.setattr(settings, "SEARCH_PROVIDER", "mock")

    adapter = SafeDorkSearchAdapter()
    assert await adapter.health_check() is True

    inp = OSINTToolInput(
        input_type="username",
        value="target_investigation_user",
        user_confirmed=True,
        authorization_scope="authorized_incident_response",
    )
    out = await adapter.execute(inp)

    assert out.status in ("success", "partial")
    assert len(out.evidence_items) >= 1
    assert "public indexed reference" in str(out.disclaimer)

    ev = out.evidence_items[0]
    assert ev.source_type == "indexed_reference"
    assert ev.confidence in ("low", "medium")
    assert "target_investigation_user" in str(ev.raw_data.get("query", ""))

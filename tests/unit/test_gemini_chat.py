"""
Unit tests for Gemini general chat integration.
"""

import pytest

from app.config import settings
from app.core.gemini_chat import generate_gemini_chat_response


@pytest.mark.asyncio
async def test_gemini_chat_returns_fallback_when_key_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    res = await generate_gemini_chat_response("Hello, how are you?")
    assert isinstance(res, str)
    assert len(res) > 10
    assert "Argus" in res or "OsintGpt" in res


@pytest.mark.asyncio
async def test_gemini_chat_handles_network_failure_gracefully(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "dummy_invalid_key")
    # Should catch error and return natural assistant fallback without crashing
    res = await generate_gemini_chat_response("Hello", timeout_seconds=0.01)
    assert isinstance(res, str)
    assert len(res) > 10

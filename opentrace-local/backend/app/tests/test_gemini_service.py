"""OpenTrace Local — Gemini Chat Service & AI Indicator Extraction Tests."""
from __future__ import annotations

from unittest.mock import patch

import pytest

from app.core.gemini_service import _local_fallback_extract, process_chat_message


def test_local_fallback_extract_sentences():
    # 1. "X is the username"
    r1 = _local_fallback_extract("namansethiiii is the username")
    assert any(i["type"] == "username" and i["value"] == "namansethiiii" for i in r1)

    # 2. "@handle in sentence"
    r2 = _local_fallback_extract("look up @johndoe on twitter")
    assert any(i["type"] == "username" and i["value"] == "johndoe" for i in r2)

    # 3. Email and domain in sentence
    r3 = _local_fallback_extract("check target email test@example.com and site victim.org")
    assert any(i["type"] == "email" and i["value"] == "test@example.com" for i in r3)
    assert any(i["type"] == "domain" and i["value"] == "victim.org" for i in r3)

@pytest.mark.asyncio
async def test_process_chat_message_fallback():
    with patch("app.core.gemini_service.settings") as s:
        s.GEMINI_API_KEY = None
        res = await process_chat_message("namansethiiii is the username")
        assert res["intent"] == "investigate"
        assert len(res["extracted_indicators"]) >= 1

"""
Tests for Osintgram Instagram OSINT Adapter.
"""

import json
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.config import settings

from app.tools.adapters.osintgram_adapter import (
    OsintgramAdapter,
    _sanitize_username,
    _cache_key,
)
from app.tools.osint_base import OSINTToolInput


def test_sanitize_username():
    assert _sanitize_username("namansethi") == "namansethi"
    assert _sanitize_username("@namansethi") == "namansethi"
    assert _sanitize_username("https://www.instagram.com/namansethi/") == "namansethi"
    assert _sanitize_username("instagram.com/naman_sethi.99") == "naman_sethi.99"
    assert _sanitize_username("user with spaces") is None
    assert _sanitize_username("a" * 35) is None
    assert _sanitize_username("") is None


def test_osintgram_metadata():
    adapter = OsintgramAdapter()
    meta = adapter.get_metadata()
    assert meta.name == "osintgram"
    assert meta.display_name == "Osintgram Instagram Intelligence"
    assert "username" in meta.supported_inputs
    assert meta.risk_level == "medium"
    assert meta.required_api_keys == ["OSINTGRAM_USERNAME", "OSINTGRAM_PASSWORD"]


def test_osintgram_availability():
    adapter = OsintgramAdapter()
    assert isinstance(adapter.is_available(), bool)


@pytest.mark.asyncio
async def test_osintgram_invalid_input():
    adapter = OsintgramAdapter()
    inp = OSINTToolInput(input_type="username", value="invalid user name with spaces!!")
    out = await adapter.execute(inp)
    assert out.status == "invalid_input"
    assert len(out.evidence_items) == 0


@pytest.mark.asyncio
async def test_osintgram_execute_success_with_json():
    adapter = OsintgramAdapter()
    fake_json = {
        "id": "123456789",
        "full_name": "Test User",
        "biography": "Security researcher & developer",
        "edge_followed_by": 1500,
        "edge_follow": 300,
        "is_business_account": True,
        "is_verified": False,
        "email": "test@example.com",
    }

    async def mock_exec(*args, **kwargs):
        if "-o" in args:
            idx = args.index("-o")
            temp_dir = args[idx + 1]
            out_file = os.path.join(temp_dir, "testuser_info.json")
            with open(out_file, "w") as f:
                json.dump(fake_json, f)
        proc = MagicMock()
        proc.returncode = 0
        proc.communicate = AsyncMock(return_value=(b"[INFO] Success", b""))
        return proc

    with patch("asyncio.create_subprocess_exec", side_effect=mock_exec):
        with patch.object(adapter, "_fetch_public_web_info", new_callable=AsyncMock) as mock_web:
            mock_web.return_value = {"status_code": 200, "followers_str": "1500"}
            inp = OSINTToolInput(input_type="username", value="testuser")
            out = await adapter.execute(inp)

            assert out.status == "success"
            assert len(out.evidence_items) == 1
            ev = out.evidence_items[0]
            assert ev.source_domain == "instagram.com"
            assert "@testuser" in ev.title
            assert ev.normalized_fields.get("followers") == 1500
            assert ev.normalized_fields.get("full_name") == "Test User"
            assert ev.normalized_fields.get("public_email") == "test@example.com"


@pytest.mark.asyncio
async def test_osintgram_execute_fallback_to_public_web():
    adapter = OsintgramAdapter()

    async def mock_exec_fail(*args, **kwargs):
        proc = MagicMock()
        proc.returncode = 1
        proc.communicate = AsyncMock(return_value=(b"", b"ClientError: needs_upgrade"))
        return proc

    mock_web_data = {
        "status_code": 200,
        "title": "Public Profile (@targetlead)",
        "description": "120 Followers, 50 Following, 10 Posts - Bio info here",
        "followers_str": "120",
        "following_str": "50",
    }

    with patch("asyncio.create_subprocess_exec", side_effect=mock_exec_fail):
        with patch.object(settings, "INSTAGRAM_SESSION_ID", None), \
             patch.dict("os.environ", {"INSTAGRAM_SESSION_ID": ""}), \
             patch.object(adapter, "_fetch_public_web_info", new_callable=AsyncMock) as mock_web:
            mock_web.return_value = mock_web_data
            inp = OSINTToolInput(input_type="username", value="targetlead")
            out = await adapter.execute(inp)

            assert out.status in ("partial", "success")
            assert len(out.evidence_items) == 1
            ev = out.evidence_items[0]
            assert "@targetlead" in ev.title
            assert "120" in ev.snippet_or_excerpt


@pytest.mark.asyncio
async def test_osintgram_execute_target_not_found():
    adapter = OsintgramAdapter()

    async def mock_exec_fail(*args, **kwargs):
        proc = MagicMock()
        proc.returncode = 1
        proc.communicate = AsyncMock(return_value=(b"", b"Error: User not found"))
        return proc

    with patch("asyncio.create_subprocess_exec", side_effect=mock_exec_fail):
        with patch.object(adapter, "_fetch_public_web_info", new_callable=AsyncMock) as mock_web:
            mock_web.return_value = {"status_code": 404, "exists": False}
            inp = OSINTToolInput(input_type="username", value="nonexistentuser999123")
            out = await adapter.execute(inp)

            assert out.status == "success"
            assert len(out.evidence_items) == 0
            assert "404" in (out.disclaimer or "")

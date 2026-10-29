"""OpenTrace Local — Hashcat Adapter Tests (Mocked)."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.local_tools.hashcat import HashcatAdapter


@pytest.mark.asyncio
async def test_hashcat_disabled_by_default():
    adapter = HashcatAdapter()
    with patch("app.local_tools.hashcat.settings") as s:
        s.HASHCAT_ENABLED = False
        findings = await adapter.run("inv_1", "ind_1", "file_hash", "5d41402abc4b2a76b9719d911017c592")
    assert findings[0].status == "disabled"
    assert "PROHIBITED" in findings[0].observed_value
    assert findings[0].identity_claim is False

@pytest.mark.asyncio
async def test_hashcat_identify_mode_offline():
    adapter = HashcatAdapter()
    sample_stdout = b"Hash-Type: 0 (MD5)\n"
    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(sample_stdout, b""))
    fake_proc.returncode = 0

    with (
        patch("app.local_tools.hashcat.settings") as s,
        patch.object(HashcatAdapter, "is_installed", return_value=True),
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
    ):
        s.HASHCAT_ENABLED = True
        s.HASHCAT_MAX_RUNTIME_SECONDS = 60
        findings = await adapter.run("inv_1", "ind_1", "file_hash", "5d41402abc4b2a76b9719d911017c592")

    assert len(findings) == 1
    assert findings[0].status == "success"
    assert "MD5" in findings[0].observed_value
    assert findings[0].data.get("plaintext_returned") is False
    assert findings[0].identity_claim is False

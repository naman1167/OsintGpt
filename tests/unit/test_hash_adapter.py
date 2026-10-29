import hashlib
import os
import tempfile

import pytest

from app.config import settings
from app.tools.adapters.hash_adapter import FileHashAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.mark.asyncio
async def test_file_hash_success() -> None:
    adapter = FileHashAdapter()
    content = b"FraudTrace forensic test payload for hashing"

    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        out = await adapter.execute(OSINTToolInput(input_type="file_path", value=tmp_path))

        assert out.status == "success"
        assert len(out.evidence_items) == 1
        ev = out.evidence_items[0]

        expected_sha256 = hashlib.sha256(content).hexdigest()
        expected_sha1 = hashlib.sha1(content).hexdigest()
        expected_md5 = hashlib.md5(content).hexdigest()

        assert ev.normalized_fields["sha256"] == expected_sha256
        assert ev.normalized_fields["sha1"] == expected_sha1
        assert ev.normalized_fields["md5"] == expected_md5
        assert ev.normalized_fields["file_size_bytes"] == len(content)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@pytest.mark.asyncio
async def test_file_hash_missing_file() -> None:
    adapter = FileHashAdapter()
    out = await adapter.execute(
        OSINTToolInput(input_type="file_path", value="/nonexistent/path/test.bin")
    )
    assert out.status == "invalid_input"
    assert "not found" in (out.error_message or "").lower()


@pytest.mark.asyncio
async def test_file_hash_size_limit_exceeded() -> None:
    adapter = FileHashAdapter()

    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        tmp.write(b"x" * 100)
        tmp_path = tmp.name

    try:
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(settings, "MAX_IMAGE_SIZE_BYTES", 50)
            out = await adapter.execute(OSINTToolInput(input_type="file_path", value=tmp_path))
            assert out.status == "invalid_input"
            assert "exceeds maximum limit" in (out.error_message or "").lower()
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

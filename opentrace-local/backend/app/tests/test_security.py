"""
OpenTrace Local — Security & Subprocess Isolation Tests.
"""

from __future__ import annotations

import io

import pytest
from PIL import Image

from app.security.mime_validator import UploadValidationError, validate_image_upload
from app.security.ssrf import SSRFSecurityError, is_ip_blocked, validate_outbound_url
from app.security.subprocess_runner import (
    SubprocessSecurityError,
    run_safe_subprocess,
    sanitize_argument,
)


def test_ssrf_blocking_private_networks() -> None:
    # Loopback
    assert is_ip_blocked("127.0.0.1")
    assert is_ip_blocked("127.0.0.2")

    # RFC1918 Private
    assert is_ip_blocked("10.0.0.1")
    assert is_ip_blocked("172.16.5.10")
    assert is_ip_blocked("192.168.1.1")

    # Cloud Metadata Service (169.254.169.254)
    assert is_ip_blocked("169.254.169.254")

    # Public safe IP
    assert not is_ip_blocked("93.184.216.34")


def test_ssrf_validate_outbound_url() -> None:
    # Safe public URLs
    assert validate_outbound_url("https://example.com/path") == "https://example.com/path"
    assert validate_outbound_url("http://github.com") == "http://github.com"

    # Block localhost & internal
    with pytest.raises(SSRFSecurityError, match="local or internal domain"):
        validate_outbound_url("http://localhost:8000/admin")

    with pytest.raises(SSRFSecurityError, match="prohibited private"):
        validate_outbound_url("http://192.168.1.1/router")

    with pytest.raises(SSRFSecurityError, match="prohibited private"):
        validate_outbound_url("http://169.254.169.254/latest/meta-data/")

    # Block embedded credentials
    with pytest.raises(SSRFSecurityError, match="embedded credentials"):
        validate_outbound_url("https://user:password@target.com")

    # Block dangerous schemes
    with pytest.raises(SSRFSecurityError, match="Prohibited URL scheme"):
        validate_outbound_url("file:///etc/passwd")


def test_subprocess_argument_sanitization() -> None:
    # Safe argument
    assert sanitize_argument("valid_username_123") == "valid_username_123"

    # Reject newlines
    with pytest.raises(SubprocessSecurityError, match="prohibited control"):
        sanitize_argument("username\nrm -rf /")

    # Reject carriage returns
    with pytest.raises(SubprocessSecurityError, match="prohibited control"):
        sanitize_argument("username\recho injection")


@pytest.mark.asyncio
async def test_subprocess_runner_allowlist_enforcement() -> None:
    # Prohibited binary must fail immediately
    with pytest.raises(SubprocessSecurityError, match="not in the allowlist"):
        await run_safe_subprocess(executable_name="rm", args=["-rf", "/"])


def test_mime_validator_image_upload() -> None:
    # Generate valid in-memory PNG
    img = Image.new("RGB", (100, 100), color="red")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    valid_bytes = buf.getvalue()

    res = validate_image_upload(valid_bytes, "test.png")
    assert res["is_valid"] is True
    assert res["format"] == "PNG"
    assert res["width"] == 100
    assert res["height"] == 100

    # Reject invalid corrupted payload
    with pytest.raises(UploadValidationError, match="Invalid image file structure"):
        validate_image_upload(b"NOT_AN_IMAGE_FILE_DATA", "test.png")

    # Reject empty file
    with pytest.raises(UploadValidationError, match="Uploaded file is empty"):
        validate_image_upload(b"", "empty.png")

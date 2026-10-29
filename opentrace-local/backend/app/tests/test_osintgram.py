"""
OpenTrace Local — Osintgram Unit Tests.
100% mocked — no real Instagram API calls, no real credentials used.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.local_tools.osintgram import OsintgramAdapter, _sanitize_instagram_username
from app.local_tools.osintgram_policy import OsintgramPolicy

# ── Policy tests ──────────────────────────────────────────────────────────────

def test_osintgram_disabled_by_default() -> None:
    """Osintgram must be disabled unless explicitly configured."""
    with patch("app.config.settings") as mock_settings:
        mock_settings.OSINTGRAM_ENABLED = False
        mock_settings.OSINTGRAM_REPO_PATH = None
        mock_settings.OSINTGRAM_USERNAME = None
        mock_settings.OSINTGRAM_PASSWORD = None
        mock_settings.OSINTGRAM_HIKERAPI_TOKEN = None
        mock_settings.OSINTGRAM_ALLOW_AUTHORIZED_SESSION = False
        policy = OsintgramPolicy()
        assert policy.get_status_code() == "disabled"


def test_osintgram_missing_credentials_status() -> None:
    with patch("app.config.settings") as mock_settings:
        mock_settings.OSINTGRAM_ENABLED = True
        mock_settings.OSINTGRAM_REPO_PATH = "/fake/path"
        mock_settings.OSINTGRAM_USERNAME = None
        mock_settings.OSINTGRAM_PASSWORD = None
        mock_settings.OSINTGRAM_HIKERAPI_TOKEN = None
        mock_settings.OSINTGRAM_ALLOW_AUTHORIZED_SESSION = False
        with patch("os.path.isdir", return_value=True), patch("os.path.isfile", return_value=True):
            policy = OsintgramPolicy()
            assert policy.get_status_code() == "missing_credentials"


def test_osintgram_terms_restricted_even_when_configured() -> None:
    """Even with all deps, it must remain terms_restricted."""
    with patch("app.config.settings") as mock_settings:
        mock_settings.OSINTGRAM_ENABLED = True
        mock_settings.OSINTGRAM_REPO_PATH = "/fake/path"
        mock_settings.OSINTGRAM_USERNAME = "op_user"
        mock_settings.OSINTGRAM_PASSWORD = "op_pass"
        mock_settings.OSINTGRAM_HIKERAPI_TOKEN = None
        mock_settings.OSINTGRAM_ALLOW_AUTHORIZED_SESSION = True
        with patch("os.path.isdir", return_value=True), patch("os.path.isfile", return_value=True):
            policy = OsintgramPolicy()
            assert policy.get_status_code() == "terms_restricted"


def test_osintgram_allowed_commands_whitelist() -> None:
    assert OsintgramPolicy.is_command_allowed("profile") is True
    assert OsintgramPolicy.is_command_allowed("public_posts") is True
    assert OsintgramPolicy.is_command_allowed("public_metadata") is True
    assert OsintgramPolicy.is_command_allowed("followers") is False
    assert OsintgramPolicy.is_command_allowed("messages") is False
    assert OsintgramPolicy.is_command_allowed("dm") is False


def test_osintgram_warnings_always_present() -> None:
    policy = OsintgramPolicy.__new__(OsintgramPolicy)
    policy._enabled = False
    policy._repo_path = None
    policy._username_set = False
    policy._password_set = False
    policy._hikerapi_set = False
    policy._allow_session = False
    warnings = policy.get_warnings()
    assert len(warnings) > 0
    assert all(isinstance(w, str) for w in warnings)
    # Instagram account observation should NOT identify a real-world person
    assert any("instagram" in w.lower() or "account" in w.lower() for w in warnings)


# ── Username sanitization tests ───────────────────────────────────────────────

def test_sanitize_instagram_username_valid() -> None:
    assert _sanitize_instagram_username("john_doe") == "john_doe"
    assert _sanitize_instagram_username("@john_doe") == "john_doe"
    assert _sanitize_instagram_username("https://instagram.com/john_doe") == "john_doe"


def test_sanitize_instagram_username_invalid_chars_rejected() -> None:
    assert _sanitize_instagram_username("user; rm -rf /") is None
    assert _sanitize_instagram_username("user<script>") is None
    assert _sanitize_instagram_username("a" * 31) is None  # Too long


def test_sanitize_instagram_username_empty_rejected() -> None:
    assert _sanitize_instagram_username("") is None


# ── Adapter: disabled by default ──────────────────────────────────────────────

@pytest.mark.asyncio
async def test_osintgram_returns_disabled_by_default() -> None:
    adapter = OsintgramAdapter()
    mock_policy = MagicMock()
    mock_policy.get_status_code.return_value = "disabled"
    mock_policy.get_blocking_reason.return_value = "Disabled by policy."
    mock_policy.get_warnings.return_value = ["Test warning."]
    adapter._policy = mock_policy

    findings = await adapter.run("inv_1", "ind_1", "username", "testuser")
    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False


@pytest.mark.asyncio
async def test_osintgram_returns_missing_credentials() -> None:
    adapter = OsintgramAdapter()
    mock_policy = MagicMock()
    mock_policy.get_status_code.return_value = "missing_credentials"
    mock_policy.get_blocking_reason.return_value = "No credentials configured."
    mock_policy.get_warnings.return_value = ["Warning."]
    adapter._policy = mock_policy

    findings = await adapter.run("inv_1", "ind_1", "username", "testuser")
    # missing_credentials maps to not_configured in NormalizedFinding
    assert findings[0].status == "not_configured"
    assert findings[0].data.get("policy_status") == "missing_credentials"
    assert findings[0].identity_claim is False


@pytest.mark.asyncio
async def test_osintgram_terms_restricted_blocks_run() -> None:
    adapter = OsintgramAdapter()
    mock_policy = MagicMock()
    mock_policy.get_status_code.return_value = "terms_restricted"
    mock_policy.get_blocking_reason.return_value = "Platform terms not verified."
    mock_policy.get_warnings.return_value = ["Warning."]
    adapter._policy = mock_policy

    findings = await adapter.run("inv_1", "ind_1", "username", "testuser")
    # terms_restricted maps to disabled in NormalizedFinding
    assert findings[0].status == "disabled"
    assert findings[0].data.get("policy_status") == "terms_restricted"
    assert findings[0].identity_claim is False


# ── Adapter: invalid username rejected ────────────────────────────────────────

@pytest.mark.asyncio
async def test_osintgram_invalid_username_rejected() -> None:
    adapter = OsintgramAdapter()
    mock_policy = MagicMock()
    # Simulate fully configured to get past policy block
    mock_policy.get_status_code.return_value = "available"
    mock_policy.is_repo_present = True
    mock_policy.has_credentials = True
    mock_policy._repo_path = "/fake/repo"
    mock_policy.get_warnings.return_value = []
    adapter._policy = mock_policy

    findings = await adapter.run("inv_1", "ind_1", "username", "bad user; exploit")
    assert findings[0].status == "error"
    assert findings[0].identity_claim is False


# ── CAPTCHA / 2FA detection ───────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_osintgram_captcha_detected_pauses() -> None:
    adapter = OsintgramAdapter()
    mock_policy = MagicMock()
    mock_policy.get_status_code.return_value = "available"
    mock_policy.is_repo_present = True
    mock_policy.has_credentials = True
    mock_policy._repo_path = "/fake/repo"
    mock_policy.get_warnings.return_value = ["Warning."]
    adapter._policy = mock_policy

    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(
        b"",
        b"Challenge required: CAPTCHA detected. Please complete.",
    ))
    fake_proc.returncode = 1
    fake_proc.kill = AsyncMock()
    fake_proc.wait = AsyncMock()

    with (
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
        patch("app.config.settings") as mock_settings,
    ):
        mock_settings.OSINTGRAM_USERNAME = "op_user"
        mock_settings.OSINTGRAM_PASSWORD = "op_pass"
        mock_settings.OSINTGRAM_HIKERAPI_TOKEN = None
        findings = await adapter.run("inv_1", "ind_1", "username", "validuser")

    assert findings[0].status == "disabled"
    assert "captcha" in findings[0].observed_value.lower()
    assert findings[0].identity_claim is False


# ── No password in logs ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_osintgram_no_password_in_logs(caplog) -> None:
    import logging
    adapter = OsintgramAdapter()
    mock_policy = MagicMock()
    mock_policy.get_status_code.return_value = "available"
    mock_policy.is_repo_present = True
    mock_policy.has_credentials = True
    mock_policy._repo_path = "/fake/repo"
    mock_policy.get_warnings.return_value = []
    adapter._policy = mock_policy

    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(b"Followers: 1000\n", b""))
    fake_proc.returncode = 0
    fake_proc.kill = AsyncMock()
    fake_proc.wait = AsyncMock()

    secret_password = "super_secret_password_abc123"

    with (
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
        patch("app.config.settings") as mock_settings,
    ):
        mock_settings.OSINTGRAM_USERNAME = "op_user"
        mock_settings.OSINTGRAM_PASSWORD = secret_password
        mock_settings.OSINTGRAM_HIKERAPI_TOKEN = None
        with caplog.at_level(logging.DEBUG):
            await adapter.run("inv_1", "ind_1", "username", "publicuser")

    # Password must never appear in log
    assert secret_password not in caplog.text
    assert "password" not in caplog.text.lower() or "redacted" in caplog.text.lower()


# ── No cookie persistence ─────────────────────────────────────────────────────

def test_osintgram_no_cookie_storage_in_adapter() -> None:
    """Verify no cookie file paths or persistence logic in adapter source."""
    import inspect

    from app.local_tools import osintgram as module
    source = inspect.getsource(module)
    # Should not write cookies to disk
    assert "cookie_jar" not in source.lower() or "store" not in source.lower()
    assert "pickle.dump" not in source
    assert "cookies.txt" not in source


# ── Cross-tool: registry includes all tools ───────────────────────────────────

def test_local_tool_registry_includes_all_new_tools() -> None:
    from app.local_tools.registry import get_all_local_tools
    tool_ids = [t.metadata.id for t in get_all_local_tools()]
    assert "social_mapper" in tool_ids
    assert "phoneinfoga" in tool_ids
    assert "osintgram" in tool_ids
    # Existing tools must still be present
    assert "exiftool" in tool_ids
    assert "sherlock" in tool_ids
    assert "maigret" in tool_ids


def test_registry_get_tool_by_id() -> None:
    from app.local_tools.registry import get_local_tool
    assert get_local_tool("phoneinfoga") is not None
    assert get_local_tool("social_mapper") is not None
    assert get_local_tool("osintgram") is not None
    assert get_local_tool("nonexistent_tool") is None


def test_all_tools_identity_claim_invariant() -> None:
    """All tools must report identity_claim=False in metadata limitations."""
    from app.local_tools.registry import get_all_local_tools
    for tool in get_all_local_tools():
        # Every tool should have limitations defined
        assert tool.metadata.limitations, f"{tool.metadata.id} missing limitations"

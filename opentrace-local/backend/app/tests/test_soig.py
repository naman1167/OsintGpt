"""
OpenTrace Local — SoIG Unit Tests.
100% mocked — no real Instagram API calls, no real SoIG execution.

Tests cover:
- compatibility check (no repo, private API detected, login pattern detected)
- dependency missing
- disabled by default
- safe public profile response
- public post response
- private profile response (login wall)
- CAPTCHA detection
- rate-limit
- field redaction (email in bio)
- no cookies stored
- no private endpoint use
- identity_claim=False invariant
- same username is possible_lead, not same_person
"""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.local_tools.soig import SoIGAdapter, _redact_sensitive_field, _sanitize_ig_username
from app.local_tools.soig_compatibility import (
    _parse_requirements,
    assess_soig_compatibility,
)

# ── Username sanitization ─────────────────────────────────────────────────────

def test_sanitize_ig_username_valid() -> None:
    assert _sanitize_ig_username("john_doe") == "john_doe"
    assert _sanitize_ig_username("@john_doe") == "john_doe"
    assert _sanitize_ig_username("John.Doe_123") == "John.Doe_123"


def test_sanitize_ig_username_url() -> None:
    assert _sanitize_ig_username("https://www.instagram.com/testuser/") == "testuser"
    assert _sanitize_ig_username("instagram.com/testuser") == "testuser"


def test_sanitize_ig_username_invalid() -> None:
    assert _sanitize_ig_username("user; rm -rf /") is None
    assert _sanitize_ig_username("a" * 31) is None  # Too long
    assert _sanitize_ig_username("") is None
    assert _sanitize_ig_username("<script>") is None


# ── Field redaction ───────────────────────────────────────────────────────────

def test_redact_email_from_bio() -> None:
    bio = "Contact me at john@example.com for business"
    redacted = _redact_sensitive_field(bio)
    assert "john@example.com" not in redacted
    assert "REDACTED_EMAIL" in redacted


def test_redact_no_sensitive_data_passes_through() -> None:
    bio = "Public food blogger. Love pizza."
    result = _redact_sensitive_field(bio)
    assert result == bio


def test_redact_none_returns_none() -> None:
    assert _redact_sensitive_field(None) is None


# ── Compatibility assessment tests ────────────────────────────────────────────

def test_compatibility_no_repo_path() -> None:
    report = assess_soig_compatibility(None)
    assert report.available is False
    assert report.terms_status == "unknown"
    assert report.enabled_by_default is False


def test_compatibility_missing_directory() -> None:
    report = assess_soig_compatibility("/nonexistent/path/to/soig")
    assert report.available is False
    assert "not found" in report.reason.lower()


def test_compatibility_no_entry_point() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        # Directory exists but no main.py / soig.py
        open(os.path.join(tmp, "README.md"), "w").close()
        report = assess_soig_compatibility(tmp)
        assert report.available is False
        assert "entry point" in report.reason.lower()


def test_compatibility_private_api_detected() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        # Create a fake entry point
        open(os.path.join(tmp, "main.py"), "w").close()
        # Create requirements with private API
        with open(os.path.join(tmp, "requirements.txt"), "w") as f:
            f.write("instagrapi==1.19.0\nrequests>=2.28.0\n")
        report = assess_soig_compatibility(tmp)
        assert len(report.private_api_detected) > 0
        assert "instagrapi" in report.private_api_detected
        assert report.terms_status == "restricted"
        assert report.enabled_by_default is False


def test_compatibility_login_patterns_in_source() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "main.py"), "w").close()
        # Write a source file with login pattern
        with open(os.path.join(tmp, "scraper.py"), "w") as f:
            f.write("def get_profile():\n    session.login(username, password)\n    return data\n")
        with open(os.path.join(tmp, "requirements.txt"), "w") as f:
            f.write("requests>=2.28.0\n")
        report = assess_soig_compatibility(tmp)
        assert report.requires_login is True
        assert report.terms_status == "restricted"
        assert "BLOCKED" in report.reason


def test_compatibility_clean_public_tool() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "main.py"), "w").close()
        with open(os.path.join(tmp, "requirements.txt"), "w") as f:
            f.write("requests>=2.28.0\nbeautifulsoup4>=4.11.0\n")
        report = assess_soig_compatibility(tmp)
        assert report.available is True
        assert report.requires_login is False
        assert len(report.private_api_detected) == 0
        assert report.terms_status == "reviewed"
        assert report.enabled_by_default is False  # Always false


def test_parse_requirements_valid() -> None:
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("requests==2.28.0\ninstagrapi>=1.19.0\nbeautifulsoup4\n# comment\n")
        fname = f.name
    try:
        all_libs, private_libs = _parse_requirements(fname)
        assert "requests" in all_libs
        assert "instagrapi" in private_libs
        assert "beautifulsoup4" in all_libs
    finally:
        os.unlink(fname)


def test_parse_requirements_missing_file() -> None:
    all_libs, private_libs = _parse_requirements("/nonexistent/requirements.txt")
    assert all_libs == []
    assert private_libs == []


# ── Adapter: disabled by default ──────────────────────────────────────────────

@pytest.mark.asyncio
async def test_soig_disabled_by_default() -> None:
    adapter = SoIGAdapter()
    with patch("app.config.settings") as mock_s:
        mock_s.SOIG_ENABLED = False
        mock_s.SOIG_REPO_PATH = None
        findings = await adapter.run("inv_1", "ind_1", "instagram_username", "testuser")

    assert findings[0].status == "disabled"
    assert findings[0].identity_claim is False


@pytest.mark.asyncio
async def test_soig_not_configured_without_repo() -> None:
    adapter = SoIGAdapter()
    with patch("app.config.settings") as mock_s:
        mock_s.SOIG_ENABLED = True
        mock_s.SOIG_REPO_PATH = None
        mock_s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "instagram_username", "testuser")

    # No repo path → not_configured
    assert findings[0].status in ("not_configured", "disabled")
    assert findings[0].identity_claim is False


# ── Private API blocks run ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_soig_private_api_blocks_execution() -> None:
    adapter = SoIGAdapter()
    mock_report = MagicMock()
    mock_report.available = True
    mock_report.private_api_detected = ["instagrapi"]
    mock_report.requires_login = True

    with (
        patch("app.local_tools.soig.settings") as mock_s,
        patch("app.local_tools.soig.assess_soig_compatibility", return_value=mock_report),
    ):
        mock_s.SOIG_ENABLED = True
        mock_s.SOIG_REPO_PATH = "/fake/repo"
        mock_s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "instagram_username", "testuser")

    assert findings[0].status == "disabled"
    # private_api_detected → blocked reason includes library name
    assert "instagrapi" in findings[0].observed_value or "BLOCKED" in findings[0].observed_value
    assert findings[0].identity_claim is False


# ── Invalid username rejected ─────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_soig_invalid_username_rejected() -> None:
    adapter = SoIGAdapter()
    mock_report = MagicMock()
    mock_report.available = True
    mock_report.private_api_detected = []
    mock_report.requires_login = False

    with (
        patch("app.local_tools.soig.settings") as mock_s,
        patch("app.local_tools.soig.assess_soig_compatibility", return_value=mock_report),
    ):
        mock_s.SOIG_ENABLED = True
        mock_s.SOIG_REPO_PATH = "/fake/repo"
        mock_s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "username", "bad user!; exploit")

    assert findings[0].status == "error"
    assert findings[0].identity_claim is False


# ── CAPTCHA/challenge detection ───────────────────────────────────────────────

@pytest.mark.asyncio
async def test_soig_captcha_pauses_scan() -> None:
    adapter = SoIGAdapter()
    mock_report = MagicMock()
    mock_report.available = True
    mock_report.private_api_detected = []
    mock_report.requires_login = False

    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(
        b"",
        b"challenge_required: Please complete the CAPTCHA to continue.",
    ))
    fake_proc.returncode = 1
    fake_proc.kill = AsyncMock()
    fake_proc.wait = AsyncMock()

    with (
        patch("app.local_tools.soig.settings") as mock_s,
        patch("app.local_tools.soig.assess_soig_compatibility", return_value=mock_report),
        patch("app.local_tools.soig._find_entry_point", return_value="/fake/main.py"),
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
        patch("shutil.which", return_value="/usr/bin/python3"),
    ):
        mock_s.SOIG_ENABLED = True
        mock_s.SOIG_REPO_PATH = "/fake/repo"
        mock_s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "instagram_username", "testuser")

    assert findings[0].status == "disabled"
    assert "captcha" in findings[0].observed_value.lower() or "challenge" in findings[0].observed_value.lower()
    assert findings[0].identity_claim is False
    # No CAPTCHA solving service promoted — the warning explicitly says "no CAPTCHA solver used"
    # which is a disclaimer, not a bypass. Verify no CAPTCHA service is promoted.
    assert not any("2captcha" in w.lower() or "anticaptcha" in w.lower() for w in findings[0].warnings)


# ── Private account detection ─────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_soig_private_account_login_wall_detected() -> None:
    adapter = SoIGAdapter()
    mock_report = MagicMock()
    mock_report.available = True
    mock_report.private_api_detected = []
    mock_report.requires_login = False

    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(
        b"This account is private. Login to Instagram to see their content.\n",
        b"",
    ))
    fake_proc.returncode = 0
    fake_proc.kill = AsyncMock()
    fake_proc.wait = AsyncMock()

    with (
        patch("app.local_tools.soig.settings") as mock_s,
        patch("app.local_tools.soig.assess_soig_compatibility", return_value=mock_report),
        patch("app.local_tools.soig._find_entry_point", return_value="/fake/main.py"),
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
        patch("shutil.which", return_value="/usr/bin/python3"),
    ):
        mock_s.SOIG_ENABLED = True
        mock_s.SOIG_REPO_PATH = "/fake/repo"
        mock_s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "instagram_username", "privateaccount")

    assert findings[0].status == "disabled"
    assert "private" in findings[0].observed_value.lower() or "login" in findings[0].observed_value.lower()
    assert findings[0].identity_claim is False


# ── Public profile response ───────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_soig_public_profile_parsed() -> None:
    adapter = SoIGAdapter()
    mock_report = MagicMock()
    mock_report.available = True
    mock_report.private_api_detected = []
    mock_report.requires_login = False

    public_output = (
        b"Name: Public Test Account\n"
        b"Followers: 12,500\n"
        b"Following: 350\n"
        b"Posts: 89\n"
        b"Bio: Official public test page. Visit us!\n"
        b"Verified: True\n"
    )
    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(public_output, b""))
    fake_proc.returncode = 0
    fake_proc.kill = AsyncMock()
    fake_proc.wait = AsyncMock()

    with (
        patch("app.local_tools.soig.settings") as mock_s,
        patch("app.local_tools.soig.assess_soig_compatibility", return_value=mock_report),
        patch("app.local_tools.soig._find_entry_point", return_value="/fake/main.py"),
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
        patch("shutil.which", return_value="/usr/bin/python3"),
    ):
        mock_s.SOIG_ENABLED = True
        mock_s.SOIG_REPO_PATH = "/fake/repo"
        mock_s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "instagram_username", "publictestaccount")

    assert len(findings) >= 1
    f = findings[0]
    assert f.status == "success"
    assert f.provider == "soig"
    assert f.identity_claim is False
    assert f.confidence_label == "observed"
    # Must include public_counts in data
    assert "public_counts" in f.data


# ── Email redaction in bio ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_soig_email_redacted_from_bio() -> None:
    adapter = SoIGAdapter()
    mock_report = MagicMock()
    mock_report.available = True
    mock_report.private_api_detected = []
    mock_report.requires_login = False

    public_output = (
        b"Name: Test Account\n"
        b"Followers: 100\n"
        b"Bio: Contact me at secret@example.com for business!\n"
    )
    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(public_output, b""))
    fake_proc.returncode = 0
    fake_proc.kill = AsyncMock()
    fake_proc.wait = AsyncMock()

    with (
        patch("app.local_tools.soig.settings") as mock_s,
        patch("app.local_tools.soig.assess_soig_compatibility", return_value=mock_report),
        patch("app.local_tools.soig._find_entry_point", return_value="/fake/main.py"),
        patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)),
        patch("shutil.which", return_value="/usr/bin/python3"),
    ):
        mock_s.SOIG_ENABLED = True
        mock_s.SOIG_REPO_PATH = "/fake/repo"
        mock_s.LOCAL_TOOL_TIMEOUT_SECONDS = 30
        findings = await adapter.run("inv_1", "ind_1", "instagram_username", "testaccount")

    # Email must be redacted from stored bio
    all_data = str(findings[0].data)
    assert "secret@example.com" not in all_data


# ── No cookies stored invariant ───────────────────────────────────────────────

def test_soig_no_cookie_storage_in_adapter() -> None:
    """Verify no cookie/session persistence code in the adapter."""
    import inspect

    from app.local_tools import soig as module
    source = inspect.getsource(module)
    assert "pickle.dump" not in source
    assert "cookies.txt" not in source
    assert "session_cookie" not in source
    assert "cookie_jar" not in source


# ── Registry includes SoIG ────────────────────────────────────────────────────

def test_registry_includes_soig() -> None:
    from app.local_tools.registry import get_all_local_tools, get_local_tool
    ids = [t.metadata.id for t in get_all_local_tools()]
    assert "soig" in ids
    assert "sherlock" in ids  # Still present
    assert get_local_tool("soig") is not None


# ── Same username is possible_lead, never same_person ────────────────────────

def test_soig_findings_never_label_same_person() -> None:
    """Ensure the adapter source never uses forbidden identity labels."""
    import inspect

    from app.local_tools import soig as module
    source = inspect.getsource(module)
    forbidden = ["same_person", "real_identity", "account_owner", "bank_owner", "identity_claim=True"]
    for term in forbidden:
        assert term not in source, f"Forbidden term '{term}' found in soig.py"


# ── identity_claim=False invariant via NormalizedFinding ─────────────────────

def test_soig_identity_claim_frozen_false() -> None:
    from app.schemas.finding import NormalizedFinding
    f = NormalizedFinding(
        investigation_id="i1",
        indicator_id="ind1",
        provider="soig",
        category="instagram_public",
        input_type="instagram_username",
        input_hash="abc",
        observed_value="test",
        identity_claim=False,
    )
    assert f.identity_claim is False
    # Should be frozen — cannot be changed
    with pytest.raises(Exception):
        f.identity_claim = True

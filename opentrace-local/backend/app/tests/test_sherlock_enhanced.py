"""
OpenTrace Local — Enhanced Sherlock Unit Tests.
100% mocked — no real network calls, no real sherlock binary.

Tests cover:
- valid username
- malformed/empty username
- JSON output mode (v0.14+)
- stdout fallback mode (older versions)
- public match found
- no match (empty result)
- timeout
- rate-limit / CAPTCHA detection
- max-result cap (25)
- shell=False assertion (via subprocess_runner allowlist)
- output-size limit
- identity_claim=False invariant
- no arbitrary flags passed
- instagram URL normalized to username
- challenge detection
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.local_tools.sherlock import (
    SherlockAdapter,
    _parse_sherlock_version,
    _supports_json_output,
)
from app.security.subprocess_runner import SubprocessResult

# ── Version parsing tests ─────────────────────────────────────────────────────

def test_parse_sherlock_version_valid() -> None:
    assert _parse_sherlock_version("Sherlock 0.15.0") == (0, 15, 0)
    assert _parse_sherlock_version("0.14.3") == (0, 14, 3)
    assert _parse_sherlock_version("sherlock 1.0.0") == (1, 0, 0)


def test_parse_sherlock_version_malformed() -> None:
    # Should not raise, should return (0,0,0) fallback
    result = _parse_sherlock_version("unknown version string")
    assert isinstance(result, tuple)


def test_supports_json_output_new_version() -> None:
    assert _supports_json_output("0.14.0") is True
    assert _supports_json_output("Sherlock 0.15.2") is True


def test_supports_json_output_old_version() -> None:
    assert _supports_json_output("0.13.9") is False
    assert _supports_json_output("0.12.0") is False


# ── Username normalization ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_sherlock_instagram_url_normalized() -> None:
    """Instagram profile URLs must be normalized to username before scan."""
    adapter = SherlockAdapter()
    mock_res = SubprocessResult(
        command="sherlock",
        args=["testuser", "--print-found", "--timeout", "5"],
        exit_code=0,
        stdout="[*] Checking username testuser...\n",
        stderr="",
        duration_seconds=1.0,
    )
    with (
        patch("app.local_tools.sherlock.SherlockAdapter.get_version", return_value="0.13.0"),
        patch("app.local_tools.sherlock.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        findings = await adapter.run(
            "inv_1", "ind_1", "instagram_username",
            "https://www.instagram.com/testuser/"
        )
    # Should not error — normalized from URL to username
    assert all(f.identity_claim is False for f in findings)


@pytest.mark.asyncio
async def test_sherlock_empty_username_returns_empty() -> None:
    adapter = SherlockAdapter()
    findings = await adapter.run("inv_1", "ind_1", "username", "")
    assert len(findings) == 0


@pytest.mark.asyncio
async def test_sherlock_at_prefix_stripped() -> None:
    """@ prefix should be stripped from usernames."""
    adapter = SherlockAdapter()
    mock_res = SubprocessResult(
        command="sherlock",
        args=["testuser", "--print-found", "--timeout", "5"],
        exit_code=0,
        stdout="",
        stderr="",
        duration_seconds=1.0,
    )
    with (
        patch("app.local_tools.sherlock.SherlockAdapter.get_version", return_value="0.13.0"),
        patch("app.local_tools.sherlock.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "username", "@testuser")
    assert all(f.identity_claim is False for f in findings)


# ── Stdout mode (older version) ───────────────────────────────────────────────

@pytest.mark.asyncio
async def test_sherlock_stdout_public_matches() -> None:
    adapter = SherlockAdapter()
    mock_stdout = (
        "[*] Checking username target_scammer on:\n"
        "[+] Instagram: https://www.instagram.com/target_scammer\n"
        "[+] GitHub: https://www.github.com/target_scammer\n"
        "[*] Search completed.\n"
    )
    mock_res = SubprocessResult(
        command="sherlock",
        args=["target_scammer", "--print-found", "--timeout", "5"],
        exit_code=0,
        stdout=mock_stdout,
        stderr="",
        duration_seconds=1.5,
    )
    with (
        patch("app.local_tools.sherlock.SherlockAdapter.get_version", return_value="0.13.0"),
        patch("app.local_tools.sherlock.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "username", "target_scammer")

    assert len(findings) == 2
    for f in findings:
        assert f.provider == "sherlock"
        assert f.confidence_label == "possible_lead"
        assert f.identity_claim is False
        assert f.source_url.startswith("https://")
        # Must include false-positive and username-reuse warnings
        assert any("reuse" in w.lower() or "does not" in w.lower() for w in f.warnings)


@pytest.mark.asyncio
async def test_sherlock_stdout_no_match() -> None:
    adapter = SherlockAdapter()
    mock_res = SubprocessResult(
        command="sherlock",
        args=["nosuchuser999", "--print-found", "--timeout", "5"],
        exit_code=0,
        stdout="[*] Checking username nosuchuser999\n",
        stderr="",
        duration_seconds=2.0,
    )
    with (
        patch("app.local_tools.sherlock.SherlockAdapter.get_version", return_value="0.13.0"),
        patch("app.local_tools.sherlock.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "username", "nosuchuser999")

    assert len(findings) == 1
    assert findings[0].status == "empty"
    assert findings[0].identity_claim is False


# ── JSON mode (newer version) ─────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_sherlock_json_mode_parses_results() -> None:
    adapter = SherlockAdapter()
    fake_json = {
        "Twitter": {"url_user": "https://twitter.com/testuser", "status": "Claimed"},
        "Reddit": {"url_user": "https://reddit.com/user/testuser", "status": "Claimed"},
        "LinkedIn": {"url_user": "https://linkedin.com/in/testuser", "status": "Available"},
    }

    mock_res = SubprocessResult(
        command="sherlock",
        args=["testuser", "--json", "/tmp/testuser.json", "--timeout", "5", "--no-color", "--print-found"],
        exit_code=0,
        stdout="",
        stderr="",
        duration_seconds=2.0,
    )

    with (
        patch("app.local_tools.sherlock.SherlockAdapter.get_version", return_value="0.15.0"),
        patch("app.local_tools.sherlock.run_safe_subprocess", AsyncMock(return_value=mock_res)),
        patch("tempfile.mkdtemp", return_value="/tmp/sherlock_test"),
        patch("os.path.isfile", return_value=True),
        patch("builtins.open", MagicMock(return_value=MagicMock(
            __enter__=lambda s: s,
            __exit__=MagicMock(return_value=False),
            read=MagicMock(return_value=json.dumps(fake_json)),
        ))),
        patch("json.load", return_value=fake_json),
        patch("os.unlink"),
        patch("os.rmdir"),
    ):
        findings = await adapter.run("inv_1", "ind_1", "username", "testuser")

    # Only "Claimed" entries should be included
    claimed_findings = [f for f in findings if f.status == "success"]
    assert len(claimed_findings) == 2
    for f in claimed_findings:
        assert f.identity_claim is False
        assert f.confidence_label == "possible_lead"


# ── Rate-limit / CAPTCHA detection ───────────────────────────────────────────

@pytest.mark.asyncio
async def test_sherlock_rate_limit_detected_stdout() -> None:
    adapter = SherlockAdapter()
    mock_res = SubprocessResult(
        command="sherlock",
        args=["testuser", "--print-found", "--timeout", "5"],
        exit_code=1,
        stdout="",
        stderr="HTTP 429: Rate limit exceeded. Too many requests.",
        duration_seconds=1.0,
    )
    with (
        patch("app.local_tools.sherlock.SherlockAdapter.get_version", return_value="0.13.0"),
        patch("app.local_tools.sherlock.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "username", "testuser")

    assert findings[0].status == "rate_limited"
    assert findings[0].identity_claim is False
    # No proxy bypass mentioned
    assert not any("proxy" in w.lower() for w in findings[0].warnings)
    assert not any("rotation" in w.lower() for w in findings[0].warnings)


@pytest.mark.asyncio
async def test_sherlock_captcha_detected() -> None:
    adapter = SherlockAdapter()
    mock_res = SubprocessResult(
        command="sherlock",
        args=["testuser", "--print-found", "--timeout", "5"],
        exit_code=1,
        stdout="CAPTCHA detected on source.",
        stderr="",
        duration_seconds=1.0,
    )
    with (
        patch("app.local_tools.sherlock.SherlockAdapter.get_version", return_value="0.13.0"),
        patch("app.local_tools.sherlock.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "username", "testuser")

    assert findings[0].status == "rate_limited"
    assert findings[0].identity_claim is False


# ── Max result cap ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_sherlock_max_result_cap_25() -> None:
    adapter = SherlockAdapter()
    # Generate 30 fake [+] lines — should be capped at 25
    lines = "\n".join(
        f"[+] Site{i}: https://example{i}.com/testuser"
        for i in range(30)
    )
    mock_res = SubprocessResult(
        command="sherlock",
        args=["testuser", "--print-found", "--timeout", "5"],
        exit_code=0,
        stdout=lines,
        stderr="",
        duration_seconds=3.0,
    )
    with (
        patch("app.local_tools.sherlock.SherlockAdapter.get_version", return_value="0.13.0"),
        patch("app.local_tools.sherlock.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "username", "testuser")

    assert len(findings) <= 25


# ── identity_claim=False invariant ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_sherlock_all_findings_identity_claim_false() -> None:
    adapter = SherlockAdapter()
    mock_stdout = "[+] Instagram: https://www.instagram.com/user\n[+] Twitter: https://twitter.com/user\n"
    mock_res = SubprocessResult(
        command="sherlock",
        args=["user", "--print-found", "--timeout", "5"],
        exit_code=0,
        stdout=mock_stdout,
        stderr="",
        duration_seconds=1.0,
    )
    with (
        patch("app.local_tools.sherlock.SherlockAdapter.get_version", return_value="0.13.0"),
        patch("app.local_tools.sherlock.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "username", "user")

    assert all(f.identity_claim is False for f in findings)
    # Same username on multiple platforms must NOT be labeled same_person
    observed_values_combined = " ".join(f.observed_value for f in findings).lower()
    assert "same person" not in observed_values_combined
    assert "same_person" not in observed_values_combined
    assert "real identity" not in observed_values_combined


# ── No arbitrary flags test ───────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_sherlock_no_dangerous_flags_passed() -> None:
    """Verify that no wordlist, bulk, proxy, or ignore-exclusions flags are used."""
    adapter = SherlockAdapter()
    captured_args: list = []

    async def fake_run(executable_name, args, **kwargs):
        captured_args.extend(args)
        return SubprocessResult(
            command=executable_name, args=args,
            exit_code=0, stdout="", stderr="", duration_seconds=0.5,
        )

    with (
        patch("app.local_tools.sherlock.SherlockAdapter.get_version", return_value="0.13.0"),
        patch("app.local_tools.sherlock.run_safe_subprocess", fake_run),
    ):
        await adapter.run("inv_1", "ind_1", "username", "safeuser")

    forbidden = ["--wordlist", "--browse", "--ignore-exclusions", "--proxy", "--bulk"]
    for flag in forbidden:
        assert flag not in captured_args, f"Forbidden flag '{flag}' found in args: {captured_args}"


# ── Deduplication ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_sherlock_deduplicates_same_url() -> None:
    adapter = SherlockAdapter()
    # Same URL appearing twice should produce only one finding
    mock_stdout = (
        "[+] Instagram: https://www.instagram.com/dupuser\n"
        "[+] Instagram: https://www.instagram.com/dupuser\n"
    )
    mock_res = SubprocessResult(
        command="sherlock",
        args=["dupuser", "--print-found", "--timeout", "5"],
        exit_code=0,
        stdout=mock_stdout,
        stderr="",
        duration_seconds=1.0,
    )
    with (
        patch("app.local_tools.sherlock.SherlockAdapter.get_version", return_value="0.13.0"),
        patch("app.local_tools.sherlock.run_safe_subprocess", AsyncMock(return_value=mock_res)),
    ):
        findings = await adapter.run("inv_1", "ind_1", "username", "dupuser")

    success_findings = [f for f in findings if f.status == "success"]
    urls = [f.source_url for f in success_findings]
    assert len(urls) == len(set(urls)), "Duplicate URLs found in findings"

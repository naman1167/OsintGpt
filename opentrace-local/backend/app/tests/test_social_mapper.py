"""
OpenTrace Local — Social Mapper Unit Tests.
100% mocked — no real network calls, no real browser launches.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.local_tools.social_mapper import SocialMapperAdapter
from app.local_tools.social_mapper_config import SocialMapperConfig

# ── SocialMapperConfig tests ─────────────────────────────────────────────────

def test_config_no_repo_path() -> None:
    cfg = SocialMapperConfig(repo_path=None)
    assert cfg.repo_present is False
    assert "social_mapper repository" in cfg.get_missing_dependencies()[0]


def test_config_repo_path_missing_dir() -> None:
    cfg = SocialMapperConfig(repo_path="/nonexistent/path")
    assert cfg.repo_present is False


def test_config_all_missing() -> None:
    cfg = SocialMapperConfig(repo_path=None)
    missing = cfg.get_missing_dependencies()
    assert len(missing) >= 1  # At least repo is missing


def test_config_fully_configured_false_without_deps() -> None:
    cfg = SocialMapperConfig(repo_path=None)
    assert cfg.is_fully_configured() is False


def test_config_status_summary_contains_keys() -> None:
    cfg = SocialMapperConfig(repo_path=None)
    summary = cfg.status_summary()
    assert "repo_present" in summary
    assert "firefox_present" in summary
    assert "geckodriver_present" in summary
    assert "selenium_installed" in summary
    assert "fully_configured" in summary


# ── SocialMapperAdapter tests ─────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_social_mapper_missing_dependencies_returns_not_configured() -> None:
    adapter = SocialMapperAdapter()
    # Override config to simulate missing deps
    adapter._cfg = SocialMapperConfig(repo_path=None)

    findings = await adapter.run("inv_1", "ind_1", "username", "target_user")
    assert len(findings) == 1
    f = findings[0]
    assert f.status == "not_configured"
    assert f.provider == "social_mapper"
    assert f.identity_claim is False
    assert "missing" in f.observed_value.lower()


@pytest.mark.asyncio
async def test_social_mapper_firefox_missing_blocks() -> None:
    adapter = SocialMapperAdapter()
    mock_cfg = MagicMock()
    mock_cfg.get_missing_dependencies.return_value = ["Firefox browser binary"]
    mock_cfg.is_fully_configured.return_value = False
    mock_cfg.status_summary.return_value = {}
    adapter._cfg = mock_cfg

    findings = await adapter.run("inv_1", "ind_1", "username", "test_user")
    assert findings[0].status == "not_configured"
    assert findings[0].identity_claim is False


@pytest.mark.asyncio
async def test_social_mapper_geckodriver_missing_blocks() -> None:
    adapter = SocialMapperAdapter()
    mock_cfg = MagicMock()
    mock_cfg.get_missing_dependencies.return_value = ["geckodriver"]
    mock_cfg.is_fully_configured.return_value = False
    mock_cfg.status_summary.return_value = {}
    adapter._cfg = mock_cfg

    findings = await adapter.run("inv_1", "ind_1", "username", "test_user")
    assert findings[0].status == "not_configured"
    assert findings[0].identity_claim is False


@pytest.mark.asyncio
async def test_social_mapper_invalid_target_rejected() -> None:
    adapter = SocialMapperAdapter()
    mock_cfg = MagicMock()
    mock_cfg.get_missing_dependencies.return_value = []
    mock_cfg.is_fully_configured.return_value = True
    mock_cfg.repo_path = "/fake/repo"
    adapter._cfg = mock_cfg

    # Username with shell metacharacters must be rejected
    findings = await adapter.run("inv_1", "ind_1", "username", "user; rm -rf /")
    assert findings[0].status == "error"
    assert findings[0].identity_claim is False


@pytest.mark.asyncio
async def test_social_mapper_captcha_detection() -> None:
    adapter = SocialMapperAdapter()
    mock_cfg = MagicMock()
    mock_cfg.get_missing_dependencies.return_value = []
    mock_cfg.is_fully_configured.return_value = True
    mock_cfg.repo_path = "/fake/repo"
    adapter._cfg = mock_cfg

    # Simulate output containing captcha signal
    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(
        b"[ERROR] CAPTCHA detected on platform\n",
        b"",
    ))
    fake_proc.returncode = 1
    fake_proc.kill = MagicMock()
    fake_proc.wait = AsyncMock()

    with patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)):
        findings = await adapter.run("inv_1", "ind_1", "username", "testuser")

    assert findings[0].status == "disabled"
    assert "captcha" in findings[0].observed_value.lower()
    assert findings[0].identity_claim is False


@pytest.mark.asyncio
async def test_social_mapper_public_result_parsed() -> None:
    adapter = SocialMapperAdapter()
    mock_cfg = MagicMock()
    mock_cfg.get_missing_dependencies.return_value = []
    mock_cfg.is_fully_configured.return_value = True
    mock_cfg.repo_path = "/fake/repo"
    adapter._cfg = mock_cfg

    fake_output = b"[Twitter] https://twitter.com/testuser\n[LinkedIn] https://linkedin.com/in/testuser\n"
    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(fake_output, b""))
    fake_proc.returncode = 0
    fake_proc.kill = MagicMock()
    fake_proc.wait = AsyncMock()

    with patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)):
        findings = await adapter.run("inv_1", "ind_1", "username", "testuser")

    assert len(findings) >= 1
    for f in findings:
        assert f.identity_claim is False
        assert f.confidence_label in ("possible_lead", "unverified")
        assert "identity not independently verified" in f.observed_value.lower()


@pytest.mark.asyncio
async def test_social_mapper_no_credentials_logged(caplog) -> None:
    """Verify no credential strings appear in log output."""
    import logging
    adapter = SocialMapperAdapter()
    mock_cfg = MagicMock()
    mock_cfg.get_missing_dependencies.return_value = []
    mock_cfg.is_fully_configured.return_value = True
    mock_cfg.repo_path = "/fake/repo"
    adapter._cfg = mock_cfg

    fake_proc = AsyncMock()
    fake_proc.communicate = AsyncMock(return_value=(b"", b""))
    fake_proc.returncode = 0
    fake_proc.kill = MagicMock()
    fake_proc.wait = AsyncMock()

    with patch("asyncio.create_subprocess_exec", AsyncMock(return_value=fake_proc)):
        with caplog.at_level(logging.DEBUG):
            await adapter.run("inv_1", "ind_1", "username", "testuser")

    # No password-like strings in logs
    assert "password" not in caplog.text.lower()
    assert "secret" not in caplog.text.lower()

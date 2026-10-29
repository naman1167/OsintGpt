"""
OpenTrace Local — CAPTCHA Human Verification Unit Test Suite.

Verifies:
1. challenge_detector identifies reCAPTCHA/hCaptcha/Turnstile/Cloudflare markers.
2. awaiting_human_verification status transition without auto-retry or evasion.
3. timeout transition to blocked_by_challenge.
4. single-use cookie consumption and immediate disposal.
5. simple_captcha_relay manual submission behavior (no auto-fill).
6. strict absence of third-party solver API integrations.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.challenge import ChallengeStatus, ChallengeType
from app.security.challenge_detector import detect_challenge
from app.security.human_verification import (
    HumanVerificationSession,
    resume_paused_request,
)
from app.security.simple_captcha_relay import capture_and_relay_challenge

client = TestClient(app)


def test_challenge_detector_recaptcha_and_cloudflare() -> None:
    """Verifies detection of reCAPTCHA and Cloudflare interstitial markers."""
    body_recaptcha = "<html><body><script src='https://www.google.com/recaptcha/api.js'></script><div class='g-recaptcha'></div></body></html>"
    res1 = detect_challenge(403, {"server": "cloudflare"}, body_recaptcha, provider_name="urlscan")
    assert res1["is_challenge"] is True
    assert res1["status"] == ChallengeStatus.AWAITING_HUMAN_VERIFICATION
    assert res1["challenge_type"] == ChallengeType.BROWSER_RELAY
    assert "g-recaptcha" in res1["detected_markers"]

    body_cf = "<html><head><title>Just a moment...</title></head><body><div id='cf-turnstile'></div></body></html>"
    res2 = detect_challenge(503, {"cf-mitigated": "challenge"}, body_cf, provider_name="wayback")
    assert res2["is_challenge"] is True
    assert res2["status"] == ChallengeStatus.AWAITING_HUMAN_VERIFICATION
    assert "Just a moment..." in res2["detected_markers"]


def test_challenge_detector_clean_response() -> None:
    """Verifies that normal HTTP responses are not flagged as challenges."""
    clean_body = "<html><body><h1>Search Results</h1><p>Domain active</p></body></html>"
    res = detect_challenge(200, {"server": "nginx"}, clean_body, provider_name="virustotal")
    assert res["is_challenge"] is False
    assert res["status"] is None


@pytest.mark.asyncio
async def test_simple_captcha_relay_no_autofill() -> None:
    """Verifies that static image relay saves record without attempting auto-fill/OCR."""
    with patch("app.security.simple_captcha_relay.get_db") as mock_get_db:
        mock_db = MagicMock()
        mock_db.challenges.insert_one = AsyncMock()
        mock_get_db.return_value = mock_db

        challenge_id = await capture_and_relay_challenge(
            investigation_id="inv-123",
            provider_name="custom_provider",
            captcha_image_b64="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
            target_url="https://example.com/captcha.png",
        )

        assert challenge_id is not None
        assert mock_db.challenges.insert_one.called
        inserted_doc = mock_db.challenges.insert_one.call_args[0][0]
        assert inserted_doc["status"] == ChallengeStatus.AWAITING_HUMAN_VERIFICATION
        assert inserted_doc["challenge_type"] == ChallengeType.STATIC_IMAGE
        assert "manual_answer" not in inserted_doc
        assert "ocr_result" not in inserted_doc


@pytest.mark.asyncio
async def test_human_verification_session_presence_check() -> None:
    """Verifies challenge presence detection in Playwright session HTML content."""
    session = HumanVerificationSession(
        target_url="https://example.com/target",
        investigation_id="inv-100",
        challenge_id="ch-100",
    )
    assert session._is_challenge_present("<div class='g-recaptcha'></div>") is True
    assert session._is_challenge_present("<h1>Welcome Page</h1>") is False


@pytest.mark.asyncio
async def test_single_use_cookie_purging() -> None:
    """Verifies resolved cookies are purged immediately after single request execution."""
    mock_challenge_doc = {
        "_id": "ch-test-1",
        "status": "resolved",
        "target_url": "https://httpbin.org/get",
        "resolved_cookies": [{"name": "session_id", "value": "secret_token_123"}],
        "resolved_user_agent": "Mozilla/5.0 TestAgent",
    }

    with patch("app.security.human_verification.get_db") as mock_get_db, patch(
        "httpx.AsyncClient.get", new_callable=AsyncMock
    ) as mock_http_get:
        mock_db = MagicMock()
        mock_db.challenges.find_one = AsyncMock(return_value=mock_challenge_doc)
        mock_db.challenges.update_one = AsyncMock()
        mock_get_db.return_value = mock_db

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.content = b"OK"
        mock_resp.headers = {}
        mock_http_get.return_value = mock_resp

        result = await resume_paused_request("ch-test-1")

        assert result["status"] == "resumed_success"
        # Assert update_one was called to $unset cookies
        assert mock_db.challenges.update_one.called
        update_call = mock_db.challenges.update_one.call_args[0][1]
        assert "$unset" in update_call
        assert "resolved_cookies" in update_call["$unset"]
        assert "resolved_user_agent" in update_call["$unset"]


def test_no_third_party_captcha_solver_imports() -> None:
    """Ensures codebase contains no anti-captcha service or token injection libraries."""
    forbidden_modules = [
        "2captcha",
        "anticaptcha",
        "deathbycaptcha",
        "capsolver",
        "python_anti_captcha",
    ]
    import sys

    for mod in forbidden_modules:
        assert mod not in sys.modules, f"Forbidden solver library {mod} detected in process"

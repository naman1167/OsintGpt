"""
Unit tests for Controlled Live Google CSE Smoke Test Runner & Safety Gates.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.config import settings
from app.dorks.live_smoke_test import (
    MANDATORY_CONFIRMATION_STRING,
    SYNTHETIC_TARGET_USERNAME,
    SmokeTestGateError,
    run_controlled_live_smoke_test,
    verify_safety_gates,
)
from app.tools.base import SearchResponse, SearchResult
from app.tools.google_cse_provider import GoogleCSEProvider, _redact_sensitive_text


def test_safety_gate_disabled_by_default() -> None:
    """Smoke test must refuse to run if ENABLE_LIVE_SMOKE_TEST is False."""
    with pytest.raises(SmokeTestGateError, match="Live smoke test is DISABLED"):
        verify_safety_gates(
            enable_smoke_test=False,
            confirmation_string=MANDATORY_CONFIRMATION_STRING,
            target_username=SYNTHETIC_TARGET_USERNAME,
        )


def test_safety_gate_missing_confirmation() -> None:
    """Smoke test must refuse to run if confirmation string is empty or None."""
    with pytest.raises(SmokeTestGateError, match="Missing or invalid confirmation token"):
        verify_safety_gates(
            enable_smoke_test=True,
            confirmation_string="",
            target_username=SYNTHETIC_TARGET_USERNAME,
        )


def test_safety_gate_wrong_confirmation() -> None:
    """Smoke test must refuse to run if confirmation string does not match exactly."""
    with pytest.raises(SmokeTestGateError, match="Missing or invalid confirmation token"):
        verify_safety_gates(
            enable_smoke_test=True,
            confirmation_string="I_APPROVE_SEARCH",
            target_username=SYNTHETIC_TARGET_USERNAME,
        )


def test_safety_gate_rejects_non_synthetic_username() -> None:
    """Smoke test must strictly reject any target that is not the approved synthetic handle."""
    with pytest.raises(SmokeTestGateError, match="Forbidden target"):
        verify_safety_gates(
            enable_smoke_test=True,
            confirmation_string=MANDATORY_CONFIRMATION_STRING,
            target_username="real_person_target",
        )


def test_safety_gate_passes_for_valid_synthetic_request() -> None:
    """Safety gate must succeed when enabled and properly confirmed for synthetic target."""
    verify_safety_gates(
        enable_smoke_test=True,
        confirmation_string=MANDATORY_CONFIRMATION_STRING,
        target_username=SYNTHETIC_TARGET_USERNAME,
    )


@pytest.mark.asyncio
async def test_smoke_test_execution_mocked_success() -> None:
    """Verifies single request limit, max 3 results, provenance fields, and evidence generation."""
    mock_provider = MagicMock(spec=GoogleCSEProvider)
    mock_provider.search = AsyncMock(
        return_value=SearchResponse(
            provider_name="google_cse",
            status="success",
            results=[
                SearchResult(
                    url="https://www.instagram.com/p/synthetic_post_1/",
                    title="Synthetic Instagram Post",
                    snippet="Mentions fraudtrace_dork_demo_2026 for testing",
                    domain="instagram.com",
                    source_type="indexed_reference",
                    confidence="low",
                )
            ],
            query='site:instagram.com "fraudtrace_dork_demo_2026"',
        )
    )

    with (
        patch.object(settings, "ENABLE_LIVE_SMOKE_TEST", True),
        patch.object(settings, "LIVE_SMOKE_TEST_CONFIRMATION", MANDATORY_CONFIRMATION_STRING),
    ):
        result = await run_controlled_live_smoke_test(provider=mock_provider)

        assert result["status"] == "success"
        assert result["provider"] == "google_cse"
        assert result["query"] == 'site:instagram.com "fraudtrace_dork_demo_2026"'
        assert result["dork_id"] == "DORK-98C27D23"
        assert result["dork_provenance"] == "confirmed"
        assert "cipher387/Dorks-collections-list" in result["source_repository"]
        assert result["result_count"] == 1
        assert len(result["evidence_items"]) == 1

        ev = result["evidence_items"][0]
        assert ev["evidence_id"].startswith("EVID-LIVE-")
        assert ev["source_domain"] == "instagram.com"
        assert ev["source_type"] == "indexed_reference"
        assert ev["confidence"] == "low"
        assert "public indexed reference" in ev["disclaimer"]

        # Verify exactly one request with limit=3
        mock_provider.search.assert_awaited_once_with(
            'site:instagram.com "fraudtrace_dork_demo_2026"', limit=3
        )


@pytest.mark.asyncio
async def test_smoke_test_execution_mocked_empty_results() -> None:
    """Verifies no-results status and compliant disclaimer wording."""
    mock_provider = MagicMock(spec=GoogleCSEProvider)
    mock_provider.search = AsyncMock(
        return_value=SearchResponse(
            provider_name="google_cse",
            status="success_no_results",
            results=[],
            query='site:instagram.com "fraudtrace_dork_demo_2026"',
            error_message="No indexed result was returned for this synthetic query. This does not prove that no matching page exists.",
        )
    )

    with (
        patch.object(settings, "ENABLE_LIVE_SMOKE_TEST", True),
        patch.object(settings, "LIVE_SMOKE_TEST_CONFIRMATION", MANDATORY_CONFIRMATION_STRING),
    ):
        result = await run_controlled_live_smoke_test(provider=mock_provider)

        assert result["status"] == "success_no_results"
        assert result["result_count"] == 0
        assert "This does not prove that no matching page exists" in result["error_message"]


def test_api_key_redaction_helper() -> None:
    """Verifies that API keys are completely stripped from error strings and responses."""
    fake_key = "AIzaSyD-12345EXAMPLEKEY998877"
    raw_error = f"Google API Error with key {fake_key}: Quota exceeded for project 12345."
    redacted = _redact_sensitive_text(raw_error, fake_key)

    assert fake_key not in redacted
    assert "[REDACTED_API_KEY]" in redacted


@pytest.mark.asyncio
async def test_google_cse_unconfigured_state() -> None:
    """GoogleCSEProvider must return status='not_configured' when keys are unset."""
    provider = GoogleCSEProvider()
    with (
        patch.object(settings, "GOOGLE_CSE_API_KEY", None),
        patch.object(settings, "GOOGLE_CSE_ID", None),
    ):
        res = await provider.search("test query", limit=3)
        assert res.status == "not_configured"
        assert "missing or empty" in (res.error_message or "")


@pytest.mark.asyncio
async def test_google_cse_rate_limited_mapping() -> None:
    """GoogleCSEProvider must return status='rate_limited' upon HTTP 429."""
    provider = GoogleCSEProvider()
    fake_key = "AIzaSyD-FAKEKEY99"
    fake_cx = "0123456789:abcdef"

    mock_resp = MagicMock()
    mock_resp.status_code = 429
    mock_resp.text = f"Too Many Requests with key {fake_key}"

    with (
        patch.object(settings, "GOOGLE_CSE_API_KEY", fake_key),
        patch.object(settings, "GOOGLE_CSE_ID", fake_cx),
        patch("httpx.AsyncClient.get", AsyncMock(return_value=mock_resp)),
        patch("app.tools.google_cse_provider.get_cached_response", return_value=None),
    ):
        res = await provider.search("test query", limit=3)
        assert res.status == "rate_limited"
        assert fake_key not in (res.error_message or "")


@pytest.mark.asyncio
async def test_google_cse_quota_exceeded_mapping() -> None:
    """GoogleCSEProvider must return status='quota_exceeded' upon HTTP 403 quota error."""
    provider = GoogleCSEProvider()
    fake_key = "AIzaSyD-FAKEKEY99"
    fake_cx = "0123456789:abcdef"

    mock_resp = MagicMock()
    mock_resp.status_code = 403
    mock_resp.text = "Daily Limit Exceeded. Quota limit reached for queries."

    with (
        patch.object(settings, "GOOGLE_CSE_API_KEY", fake_key),
        patch.object(settings, "GOOGLE_CSE_ID", fake_cx),
        patch("httpx.AsyncClient.get", AsyncMock(return_value=mock_resp)),
        patch("app.tools.google_cse_provider.get_cached_response", return_value=None),
    ):
        res = await provider.search("test query", limit=3)
        assert res.status == "quota_exceeded"
        assert fake_key not in (res.error_message or "")

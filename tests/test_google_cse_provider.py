import os
from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from app.config import settings
from app.tools.google_cse_provider import (
    CACHE_DB_PATH,
    GoogleCSEProvider,
    log_query_usage,
)


@pytest.fixture(autouse=True)
def clean_cache_db() -> Generator[None, None, None]:
    # Reset/delete cache DB before/after each test
    if os.path.exists(CACHE_DB_PATH):
        try:
            os.remove(CACHE_DB_PATH)
        except OSError:
            pass
    yield
    if os.path.exists(CACHE_DB_PATH):
        try:
            os.remove(CACHE_DB_PATH)
        except OSError:
            pass


@pytest.mark.asyncio
async def test_google_cse_success() -> None:
    # Set fake credentials
    settings.GOOGLE_CSE_API_KEY = "fake-key"
    settings.GOOGLE_CSE_ID = "fake-id"
    settings.ALLOW_BILLABLE_SERVICES = False

    mock_response = {
        "items": [
            {
                "link": "https://www.instagram.com/scammer_bob_419/",
                "title": "Bob (The Trader) • Instagram",
                "snippet": "Bitcoin helper. Direct Message for info.",
            }
        ]
    }

    provider = GoogleCSEProvider()

    with patch("httpx.AsyncClient.get") as mock_get:
        mock_resp = httpx.Response(status_code=200, json=mock_response)
        mock_get.return_value = mock_resp

        resp = await provider.search("scammer_bob_419")
        assert resp.status == "success"
        assert len(resp.results) == 1
        assert resp.results[0].url == "https://www.instagram.com/scammer_bob_419/"
        assert resp.results[0].domain == "instagram.com"
        assert resp.results[0].title == "Bob (The Trader) • Instagram"
        assert resp.results[0].snippet == "Bitcoin helper. Direct Message for info."


@pytest.mark.asyncio
async def test_google_cse_missing_keys() -> None:
    # Save original settings
    orig_key = settings.GOOGLE_CSE_API_KEY
    orig_id = settings.GOOGLE_CSE_ID

    settings.GOOGLE_CSE_API_KEY = ""
    settings.GOOGLE_CSE_ID = ""

    provider = GoogleCSEProvider()
    resp = await provider.search("test query")
    assert resp.status == "not_configured"
    assert not resp.results

    # Restore original settings
    settings.GOOGLE_CSE_API_KEY = orig_key
    settings.GOOGLE_CSE_ID = orig_id


@pytest.mark.asyncio
async def test_google_cse_quota_exceeded() -> None:
    settings.GOOGLE_CSE_API_KEY = "fake-key"
    settings.GOOGLE_CSE_ID = "fake-id"
    settings.ALLOW_BILLABLE_SERVICES = False

    provider = GoogleCSEProvider()

    with patch("httpx.AsyncClient.get") as mock_get:
        mock_resp = httpx.Response(status_code=429, text="Rate Limit Exceeded")
        mock_get.return_value = mock_resp

        resp = await provider.search("test query")
        assert resp.status == "rate_limited"
        assert not resp.results
        assert "rate limit" in (resp.error_message or "").lower()


@pytest.mark.asyncio
async def test_google_cse_timeout_and_retry() -> None:
    settings.GOOGLE_CSE_API_KEY = "fake-key"
    settings.GOOGLE_CSE_ID = "fake-id"
    settings.ALLOW_BILLABLE_SERVICES = False

    provider = GoogleCSEProvider()

    with (
        patch("httpx.AsyncClient.get") as mock_get,
        patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep,
    ):
        # First attempt timeouts, second succeeds
        mock_get.side_effect = [
            httpx.TimeoutException("Connection timed out"),
            httpx.Response(
                status_code=200,
                json={
                    "items": [{"link": "https://test.com", "title": "Test", "snippet": "Snippet"}]
                },
            ),
        ]

        resp = await provider.search("test query")
        assert resp.status == "success"
        assert len(resp.results) == 1
        assert mock_get.call_count == 2
        mock_sleep.assert_called_once()


@pytest.mark.asyncio
async def test_google_cse_timeout_failure() -> None:
    settings.GOOGLE_CSE_API_KEY = "fake-key"
    settings.GOOGLE_CSE_ID = "fake-id"
    settings.ALLOW_BILLABLE_SERVICES = False

    provider = GoogleCSEProvider()

    with (
        patch("httpx.AsyncClient.get") as mock_get,
        patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep,
    ):
        # All 3 attempts time out
        mock_get.side_effect = [
            httpx.TimeoutException("Connection timed out"),
            httpx.TimeoutException("Connection timed out"),
            httpx.TimeoutException("Connection timed out"),
        ]

        resp = await provider.search("test query")
        assert resp.status == "timeout"
        assert not resp.results
        assert mock_get.call_count == 3
        assert mock_sleep.call_count == 2


@pytest.mark.asyncio
async def test_google_cse_caching() -> None:
    settings.GOOGLE_CSE_API_KEY = "fake-key"
    settings.GOOGLE_CSE_ID = "fake-id"
    settings.ALLOW_BILLABLE_SERVICES = False

    mock_response = {
        "items": [
            {
                "link": "https://example.com/cached",
                "title": "Cached Result",
                "snippet": "This is cached.",
            }
        ]
    }

    provider = GoogleCSEProvider()

    with patch("httpx.AsyncClient.get") as mock_get:
        mock_get.return_value = httpx.Response(status_code=200, json=mock_response)

        # First call: hits the mock HTTP API
        resp1 = await provider.search("cache_query")
        assert resp1.status == "success"
        assert mock_get.call_count == 1

        # Second call: should hit the cache, not the mock HTTP API
        resp2 = await provider.search("cache_query")
        assert resp2.status == "success"
        assert len(resp2.results) == 1
        assert resp2.results[0].url == "https://example.com/cached"
        # Network call count remains 1!
        assert mock_get.call_count == 1


@pytest.mark.asyncio
async def test_google_cse_billing_guard() -> None:
    settings.GOOGLE_CSE_API_KEY = "fake-key"
    settings.GOOGLE_CSE_ID = "fake-id"
    settings.ALLOW_BILLABLE_SERVICES = False

    provider = GoogleCSEProvider()

    # Log 100 queries to simulate quota limit reached
    for _ in range(100):
        log_query_usage()

    # With ALLOW_BILLABLE_SERVICES=False, it should refuse to query
    resp = await provider.search("billing_blocked_query")
    assert resp.status == "quota_exceeded"
    assert "daily free quota" in (resp.error_message or "")

    # With ALLOW_BILLABLE_SERVICES=True, it should allow query
    settings.ALLOW_BILLABLE_SERVICES = True
    with patch("httpx.AsyncClient.get") as mock_get:
        mock_get.return_value = httpx.Response(status_code=200, json={"items": []})
        resp2 = await provider.search("billing_allowed_query")
        assert resp2.status == "success_no_results"
        assert mock_get.call_count == 1

    settings.ALLOW_BILLABLE_SERVICES = False

import pytest

from app.tools.manual_provider import ManualProvider, generate_search_queries
from app.tools.mock_provider import MockProvider


@pytest.mark.asyncio
async def test_manual_provider() -> None:
    provider = ManualProvider()
    resp = await provider.search('site:instagram.com "some_user"')
    assert resp.status == "not_configured"
    assert not resp.results
    assert resp.provider_name == "manual"


def test_generate_search_queries() -> None:
    queries = generate_search_queries("alice_secure", "Alice Cybersecurity")
    assert 'site:instagram.com "alice_secure"' in queries
    assert 'site:instagram.com "Alice Cybersecurity"' in queries
    assert len(queries) == 5


@pytest.mark.asyncio
async def test_mock_provider_success() -> None:
    provider = MockProvider()
    resp = await provider.search('site:instagram.com "scammer_bob_419"')
    assert resp.status == "mock"
    assert len(resp.results) == 2
    assert resp.results[0].domain == "instagram.com"


@pytest.mark.asyncio
async def test_mock_provider_error() -> None:
    provider = MockProvider()
    resp = await provider.search("error condition query")
    assert resp.status == "error"
    assert not resp.results
    assert "Simulated mock search engine error" in (resp.error_message or "")


@pytest.mark.asyncio
async def test_mock_provider_blocked() -> None:
    provider = MockProvider()
    resp = await provider.search("blocked status request")
    assert resp.status == "blocked"
    assert not resp.results

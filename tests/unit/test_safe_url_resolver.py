from unittest.mock import patch

import httpx
import pytest

from app.core.safe_url_resolver import resolve_redirect_chain_safely


@pytest.mark.asyncio
async def test_redirect_resolver_confirmation_required() -> None:
    res = await resolve_redirect_chain_safely("https://short.link/123", user_confirmed=False)
    assert res.status == "confirmation_required"
    assert res.is_safe is False
    assert len(res.hops) == 0


@pytest.mark.asyncio
async def test_redirect_resolver_single_hop_success() -> None:
    mock_resp = httpx.Response(
        status_code=200,
        headers={"Server": "nginx/1.24", "Content-Type": "text/html"},
    )

    with (
        patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]),
        patch("httpx.AsyncClient.head", return_value=mock_resp),
    ):
        res = await resolve_redirect_chain_safely("https://example.com", user_confirmed=True)
        assert res.status == "success"
        assert res.is_safe is True
        assert len(res.hops) == 1
        assert res.hops[0].status_code == 200
        assert res.hops[0].server_header == "nginx/1.24"


@pytest.mark.asyncio
async def test_redirect_resolver_multi_hop_chain() -> None:
    resp1 = httpx.Response(status_code=301, headers={"Location": "https://landing.com/home"})
    resp2 = httpx.Response(status_code=200, headers={"Content-Type": "text/html"})

    def mock_head_side_effect(url: str, **kwargs: object) -> httpx.Response:
        if "short.link" in url:
            return resp1
        return resp2

    with (
        patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]),
        patch("httpx.AsyncClient.head", side_effect=mock_head_side_effect),
    ):
        res = await resolve_redirect_chain_safely("https://short.link/xyz", user_confirmed=True)
        assert res.status == "success"
        assert res.is_safe is True
        assert len(res.hops) == 2
        assert res.hops[0].status_code == 301
        assert res.hops[0].location_header == "https://landing.com/home"
        assert res.hops[1].status_code == 200


@pytest.mark.asyncio
async def test_redirect_resolver_blocks_private_destination() -> None:
    # Hop 1 returns redirect to 192.168.1.1
    resp1 = httpx.Response(status_code=302, headers={"Location": "http://192.168.1.1/admin"})

    with (
        patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]),
        patch("httpx.AsyncClient.head", return_value=resp1),
    ):
        res = await resolve_redirect_chain_safely(
            "https://short.link/internal", user_confirmed=True
        )
        assert res.status == "blocked"
        assert res.is_safe is False
        assert "blocked" in (res.error_message or "").lower()


@pytest.mark.asyncio
async def test_redirect_resolver_exceeds_max_hops() -> None:
    resp_loop = httpx.Response(status_code=302, headers={"Location": "https://short.link/loop"})

    with (
        patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]),
        patch("httpx.AsyncClient.head", return_value=resp_loop),
    ):
        res = await resolve_redirect_chain_safely(
            "https://short.link/loop", user_confirmed=True, max_hops=3
        )
        assert res.status == "redirect_limit_exceeded"
        assert res.is_safe is False
        assert len(res.hops) == 4

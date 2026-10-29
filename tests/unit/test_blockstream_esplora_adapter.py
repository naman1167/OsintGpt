from unittest.mock import patch

import httpx
import pytest

from app.config import settings
from app.tools.adapters.blockstream_esplora_adapter import BlockstreamEsploraAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.mark.asyncio
async def test_esplora_disabled_by_default() -> None:
    adapter = BlockstreamEsploraAdapter()
    with patch.object(settings, "ENABLE_BLOCKSTREAM", False):
        out = await adapter.execute(
            OSINTToolInput(
                input_type="crypto_address",
                value="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
                user_confirmed=True,
            )
        )
        assert out.status == "disabled"
        assert "disabled" in (out.error_message or "").lower()


@pytest.mark.asyncio
async def test_esplora_confirmation_required() -> None:
    adapter = BlockstreamEsploraAdapter()
    with patch.object(settings, "ENABLE_BLOCKSTREAM", True):
        out = await adapter.execute(
            OSINTToolInput(
                input_type="crypto_address",
                value="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
                user_confirmed=False,
            )
        )
        assert out.status == "confirmation_required"
        assert "confirmation is required" in (out.error_message or "").lower()


@pytest.mark.asyncio
async def test_esplora_address_lookup_success() -> None:
    adapter = BlockstreamEsploraAdapter()
    mock_addr_data = {
        "chain_stats": {
            "funded_txo_sum": 5000000000,
            "spent_txo_sum": 1000000000,
            "tx_count": 42,
        }
    }
    mock_txs_data = [
        {
            "txid": "4a5e1e4baab89f3a32518a88c31bc87f618f76673e2cc77ab2127b7afdeda33b",
            "fee": 1500,
            "status": {
                "confirmed": True,
                "block_height": 800000,
                "block_time": 1700000000,
            },
        }
    ]

    def mock_get_side_effect(url: str, **kwargs: object) -> httpx.Response:
        if "/txs" in url:
            return httpx.Response(status_code=200, json=mock_txs_data)
        return httpx.Response(status_code=200, json=mock_addr_data)

    with (
        patch.object(settings, "ENABLE_BLOCKSTREAM", True),
        patch("httpx.AsyncClient.get", side_effect=mock_get_side_effect),
        patch(
            "app.tools.adapters.blockstream_esplora_adapter.get_osint_cached_response",
            return_value=None,
        ),
        patch(
            "app.tools.adapters.blockstream_esplora_adapter.set_osint_cached_response"
        ) as mock_set_cache,
    ):
        out = await adapter.execute(
            OSINTToolInput(
                input_type="crypto_address",
                value="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
                user_confirmed=True,
            )
        )
        assert out.status == "success"
        assert len(out.evidence_items) == 1
        fields = out.evidence_items[0].normalized_fields
        assert fields["balance_satoshis"] == 4000000000
        assert fields["balance"] == "40.00000000 BTC"
        assert fields["transaction_count"] == 42
        assert mock_set_cache.call_count == 1


@pytest.mark.asyncio
async def test_esplora_transaction_lookup_success() -> None:
    adapter = BlockstreamEsploraAdapter()
    tx_hash = "4a5e1e4baab89f3a32518a88c31bc87f618f76673e2cc77ab2127b7afdeda33b"
    mock_tx_data = {
        "txid": tx_hash,
        "fee": 2000,
        "status": {
            "confirmed": True,
            "block_height": 850000,
            "block_time": 1720000000,
        },
    }

    with (
        patch.object(settings, "ENABLE_BLOCKSTREAM", True),
        patch(
            "httpx.AsyncClient.get", return_value=httpx.Response(status_code=200, json=mock_tx_data)
        ),
        patch(
            "app.tools.adapters.blockstream_esplora_adapter.get_osint_cached_response",
            return_value=None,
        ),
        patch("app.tools.adapters.blockstream_esplora_adapter.set_osint_cached_response"),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="transaction_hash", value=tx_hash, user_confirmed=True)
        )
        assert out.status == "success"
        assert len(out.evidence_items) == 1


@pytest.mark.asyncio
async def test_esplora_rate_limit_429() -> None:
    adapter = BlockstreamEsploraAdapter()
    with (
        patch.object(settings, "ENABLE_BLOCKSTREAM", True),
        patch("httpx.AsyncClient.get", return_value=httpx.Response(status_code=429)),
        patch(
            "app.tools.adapters.blockstream_esplora_adapter.get_osint_cached_response",
            return_value=None,
        ),
    ):
        out = await adapter.execute(
            OSINTToolInput(
                input_type="crypto_address",
                value="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
                user_confirmed=True,
            )
        )
        assert out.status == "rate_limited"

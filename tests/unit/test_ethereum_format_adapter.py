import pytest

from app.tools.adapters.ethereum_format_adapter import EthereumFormatAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.mark.asyncio
async def test_ethereum_format_valid_checksum() -> None:
    adapter = EthereumFormatAdapter()
    addr = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"
    out = await adapter.execute(OSINTToolInput(input_type="crypto_address", value=addr))
    assert out.status == "success"
    assert len(out.evidence_items) == 1
    fields = out.evidence_items[0].normalized_fields
    assert fields["chain"] == "ethereum"
    assert fields["address"] == addr
    assert fields["is_valid_format"] is True
    assert fields["has_checksum"] is True


@pytest.mark.asyncio
async def test_ethereum_format_valid_tx_hash() -> None:
    adapter = EthereumFormatAdapter()
    tx_hash = "0x35a3962635be26e79adfa7f5ee71ca60b2eb7bb2cfa4d4abfb3ef0d68b92b6a9"
    out = await adapter.execute(OSINTToolInput(input_type="transaction_hash", value=tx_hash))
    assert out.status == "success"
    fields = out.evidence_items[0].normalized_fields
    assert fields["chain"] == "ethereum"
    assert fields["transaction_hash"] == tx_hash


@pytest.mark.asyncio
async def test_ethereum_format_rejects_seed_phrase() -> None:
    adapter = EthereumFormatAdapter()
    seed = "abandon ability able about above absent absorb abstract absurd abuse access accident"
    out = await adapter.execute(OSINTToolInput(input_type="crypto_address", value=seed))
    assert out.status == "private_material_rejected"
    assert out.input_value == "[REDACTED_PRIVATE_MATERIAL]"


@pytest.mark.asyncio
async def test_ethereum_format_invalid_address() -> None:
    adapter = EthereumFormatAdapter()
    out = await adapter.execute(OSINTToolInput(input_type="crypto_address", value="0xInvalidEVM"))
    assert out.status == "invalid_input"

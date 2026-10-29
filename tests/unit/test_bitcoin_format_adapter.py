import pytest

from app.tools.adapters.bitcoin_format_adapter import BitcoinFormatAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.mark.asyncio
async def test_bitcoin_format_valid_base58() -> None:
    adapter = BitcoinFormatAdapter()
    out = await adapter.execute(
        OSINTToolInput(input_type="crypto_address", value="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa")
    )
    assert out.status == "success"
    assert len(out.evidence_items) == 1
    fields = out.evidence_items[0].normalized_fields
    assert fields["chain"] == "bitcoin"
    assert fields["network"] == "mainnet"
    assert fields["script_type"] == "p2pkh"
    assert fields["is_valid_format"] is True


@pytest.mark.asyncio
async def test_bitcoin_format_valid_bech32() -> None:
    adapter = BitcoinFormatAdapter()
    out = await adapter.execute(
        OSINTToolInput(
            input_type="crypto_address", value="bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
        )
    )
    assert out.status == "success"
    fields = out.evidence_items[0].normalized_fields
    assert fields["chain"] == "bitcoin"
    assert fields["network"] == "mainnet"
    assert fields["script_type"] == "p2wpkh"


@pytest.mark.asyncio
async def test_bitcoin_format_valid_tx_hash() -> None:
    adapter = BitcoinFormatAdapter()
    tx_hash = "4a5e1e4baab89f3a32518a88c31bc87f618f76673e2cc77ab2127b7afdeda33b"
    out = await adapter.execute(OSINTToolInput(input_type="transaction_hash", value=tx_hash))
    assert out.status == "success"
    fields = out.evidence_items[0].normalized_fields
    assert fields["chain"] == "bitcoin"
    assert fields["transaction_hash"] == tx_hash


@pytest.mark.asyncio
async def test_bitcoin_format_rejects_private_key() -> None:
    adapter = BitcoinFormatAdapter()
    wif = "5HueCGU8rMjxEXxiPuD5BDku4MkFqeZyd4dZ1jvhTVqvbTLvyTJ"
    out = await adapter.execute(OSINTToolInput(input_type="crypto_address", value=wif))
    assert out.status == "private_material_rejected"
    assert out.input_value == "[REDACTED_PRIVATE_MATERIAL]"


@pytest.mark.asyncio
async def test_bitcoin_format_invalid_address() -> None:
    adapter = BitcoinFormatAdapter()
    out = await adapter.execute(
        OSINTToolInput(input_type="crypto_address", value="not_a_bitcoin_address_12345")
    )
    assert out.status == "invalid_input"

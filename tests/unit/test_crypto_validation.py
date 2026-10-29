from app.core.crypto_validation import (
    is_private_key_or_seed_phrase,
    mask_crypto_address,
    validate_bitcoin_address,
    validate_crypto_tx_hash,
    validate_evm_address,
)


def test_bitcoin_base58_p2pkh_and_p2sh() -> None:
    # Mainnet P2PKH (starts with 1)
    val1 = validate_bitcoin_address("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa")
    assert val1.is_valid is True
    assert val1.network == "mainnet"
    assert val1.script_type == "p2pkh"

    # Mainnet P2SH (starts with 3)
    val2 = validate_bitcoin_address("3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy")
    assert val2.is_valid is True
    assert val2.network == "mainnet"
    assert val2.script_type == "p2sh"

    # Testnet P2PKH (starts with m or n)
    val3 = validate_bitcoin_address("mipcBbFg9gMiCh81Kj8tqqdgoZub1ZJRfn")
    assert val3.is_valid is True
    assert val3.network == "testnet"
    assert val3.script_type == "p2pkh"


def test_bitcoin_bech32_segwit_and_taproot() -> None:
    # Mainnet Native SegWit P2WPKH (bc1q...)
    val1 = validate_bitcoin_address("bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq")
    assert val1.is_valid is True
    assert val1.network == "mainnet"
    assert val1.script_type == "p2wpkh"

    # Mainnet Taproot P2TR (bc1p...)
    val2 = validate_bitcoin_address(
        "bc1p0xlxvlhemja6c4dqv22uapctqupfhlxm9h8z3k2e72q4k9hcz7vqzk5jj0"
    )
    assert val2.is_valid is True
    assert val2.network == "mainnet"
    assert val2.script_type == "p2tr"

    # Testnet SegWit (tb1q...)
    val3 = validate_bitcoin_address("tb1qw508d6qejxtdg4y5r3zarvary0c5xw7kxpjzsx")
    assert val3.is_valid is True
    assert val3.network == "testnet"


def test_invalid_bitcoin_addresses() -> None:
    # Invalid characters / checksum
    assert validate_bitcoin_address("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNb").is_valid is False
    assert validate_bitcoin_address("bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kxxxxxx").is_valid is False
    assert validate_bitcoin_address("invalid_random_string").is_valid is False
    assert validate_bitcoin_address("").is_valid is False


def test_evm_address_and_checksum_validation() -> None:
    # EIP-55 valid checksum address
    val1 = validate_evm_address("0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed")
    assert val1.is_valid is True
    assert val1.has_checksum is True

    # Valid lowercase EVM address
    val2 = validate_evm_address("0x5aaeb6053f3e94c9b9a09f33669435e7ef1beaed")
    assert val2.is_valid is True
    assert val2.has_checksum is False

    # Invalid EVM address (length / non-hex)
    assert validate_evm_address("0x5aaeb6053f3e94c9b9a09f33669435e7ef1beae").is_valid is False
    assert validate_evm_address("0xZZZZb6053F3E94C9b9A09f33669435E7Ef1BeAed").is_valid is False


def test_transaction_hash_validation() -> None:
    # Bitcoin 64-hex transaction hash
    tx1 = validate_crypto_tx_hash(
        "4a5e1e4baab89f3a32518a88c31bc87f618f76673e2cc77ab2127b7afdeda33b"
    )
    assert tx1.is_valid is True
    assert tx1.chain == "bitcoin"

    # EVM 0x+64-hex transaction hash
    tx2 = validate_crypto_tx_hash(
        "0x35a3962635be26e79adfa7f5ee71ca60b2eb7bb2cfa4d4abfb3ef0d68b92b6a9"
    )
    assert tx2.is_valid is True
    assert tx2.chain == "ethereum"

    assert validate_crypto_tx_hash("short_hash").is_valid is False


def test_private_material_detection() -> None:
    # BIP-39 12-word seed phrase
    seed = "abandon ability able about above absent absorb abstract absurd abuse access accident"
    is_p, reason = is_private_key_or_seed_phrase(seed)
    assert is_p is True
    assert "seed phrase" in reason.lower()

    # Bitcoin WIF Private Key
    wif = "5HueCGU8rMjxEXxiPuD5BDku4MkFqeZyd4dZ1jvhTVqvbTLvyTJ"
    is_wif, wif_reason = is_private_key_or_seed_phrase(wif)
    assert is_wif is True
    assert "wif" in wif_reason.lower()

    # Extended Private Key (xprv)
    xprv = "xprv9s21ZrQH143K3QTDL4LXw2F7HEK3wJUD2nW2nRk4stbPy6cq3jPPqjiChkVvvNKmPGJxWUtg6LnF5kejMRNNU3TGtRBeJgk33yuGBxrMPHL"
    is_xprv, _ = is_private_key_or_seed_phrase(xprv)
    assert is_xprv is True

    # Standard public address is NOT private material
    is_pub, _ = is_private_key_or_seed_phrase("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa")
    assert is_pub is False


def test_mask_crypto_address_helper() -> None:
    assert mask_crypto_address("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa") == "1A1z...vfNa"
    assert mask_crypto_address("0x71C633C0F5e79124398066579294e02b70f45678") == "0x71C6...5678"
    assert mask_crypto_address("short") == "short"

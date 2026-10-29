from app.core.crypto_validation import (
    is_private_key_or_seed_phrase,
    mask_crypto_address,
    validate_bitcoin_address,
    validate_crypto_tx_hash,
)
from app.tools.adapters.crypto_format_base import CryptoLookupResult
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)


class BitcoinFormatAdapter(OSINTToolProvider):
    """
    Defensive local Bitcoin address and transaction hash format validator.
    Validates Base58Check (P2PKH, P2SH), Bech32/Bech32m (SegWit, Taproot),
    and 64-hex transaction hashes locally with zero external network requests.
    Strictly detects and rejects private keys and seed phrases.
    """

    metadata = OSINTToolMetadata(
        name="bitcoin_format",
        display_name="Local Bitcoin Format Validator (Base58/Bech32)",
        description="Local cryptographic verification of Bitcoin address formats, script types, networks, and transaction hashes.",
        supported_inputs=["crypto_address", "transaction_hash", "crypto"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=300,
        default_cache_ttl=86400,
        terms_url="https://github.com/bitcoin/bips",
        privacy_notes="100% local validation. Zero wallet data transmitted externally.",
        limitations_disclaimer="Syntactic validation confirms cryptographic formatting only. It does not confirm address activity, wallet ownership, or the identity of any person.",
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        # 1. Private material security check
        is_private, reason = is_private_key_or_seed_phrase(raw_val)
        if is_private:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="private_material_rejected",
                input_type=tool_input.input_type,
                input_value="[REDACTED_PRIVATE_MATERIAL]",
                error_message=f"Private key or seed phrase rejected for security: {reason}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 2. Check if transaction hash
        tx_val = validate_crypto_tx_hash(raw_val)
        if tx_val.is_valid and tx_val.chain == "bitcoin":
            masked = mask_crypto_address(raw_val)
            limitations = [
                self.metadata.limitations_disclaimer,
                "Transaction hash syntax valid; query public explorer to verify block confirmation.",
            ]
            res = CryptoLookupResult(
                original_input_type=tool_input.input_type,
                normalized_value=raw_val,
                masked_value=masked,
                chain="bitcoin",
                network="mainnet",
                address_valid=False,
                transaction_hash_valid=True,
                source="local_format_validator",
                provider=self.metadata.name,
                confidence="high",
                limitations=limitations,
                status="success",
            )
            ev = OSINTEvidenceData(
                source_url="local://bitcoin_format",
                source_domain="bitcoin_network",
                source_type="crypto_validation",
                title=f"Bitcoin Transaction Hash: {masked}",
                snippet_or_excerpt=f"Valid Bitcoin 64-hex transaction hash format: {masked}",
                raw_data=res.model_dump(),
                normalized_fields={
                    "chain": "bitcoin",
                    "transaction_hash": raw_val,
                    "masked_hash": masked,
                    "is_valid_format": True,
                },
                confidence="high",
                limitations=limitations,
            )
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                tool_version="1.0.0",
                status="success",
                input_type=tool_input.input_type,
                input_value=raw_val,
                evidence_items=[ev],
                cached=False,
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 3. Check if Bitcoin address
        addr_val = validate_bitcoin_address(raw_val)
        if addr_val.is_valid:
            masked = mask_crypto_address(raw_val)
            limitations = [
                self.metadata.limitations_disclaimer,
                f"Address conforms to Bitcoin {addr_val.script_type.upper()} on {addr_val.network}.",
            ]
            res = CryptoLookupResult(
                original_input_type=tool_input.input_type,
                normalized_value=raw_val,
                masked_value=masked,
                chain="bitcoin",
                network=addr_val.network,
                address_valid=True,
                transaction_hash_valid=False,
                source="local_format_validator",
                provider=self.metadata.name,
                confidence="high",
                limitations=limitations,
                status="success",
            )
            ev = OSINTEvidenceData(
                source_url="local://bitcoin_format",
                source_domain="bitcoin_network",
                source_type="crypto_validation",
                title=f"Bitcoin Address Format: {masked} ({addr_val.network})",
                snippet_or_excerpt=f"Address: {masked} | Chain: Bitcoin | Network: {addr_val.network} | Type: {addr_val.script_type.upper()}",
                raw_data=res.model_dump(),
                normalized_fields={
                    "chain": "bitcoin",
                    "address": raw_val,
                    "masked_address": masked,
                    "network": addr_val.network,
                    "script_type": addr_val.script_type,
                    "is_valid_format": True,
                },
                confidence="high",
                limitations=limitations,
            )
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                tool_version="1.0.0",
                status="success",
                input_type=tool_input.input_type,
                input_value=raw_val,
                evidence_items=[ev],
                cached=False,
                disclaimer=self.metadata.limitations_disclaimer,
            )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status="invalid_input",
            input_type=tool_input.input_type,
            input_value=raw_val,
            error_message=addr_val.error_reason
            or "Input is not a recognized Bitcoin address or transaction hash.",
            disclaimer=self.metadata.limitations_disclaimer,
        )

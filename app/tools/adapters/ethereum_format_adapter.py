from app.core.crypto_validation import (
    is_private_key_or_seed_phrase,
    mask_crypto_address,
    validate_crypto_tx_hash,
    validate_evm_address,
)
from app.tools.adapters.crypto_format_base import CryptoLookupResult
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)


class EthereumFormatAdapter(OSINTToolProvider):
    """
    Defensive local Ethereum / EVM address and transaction hash format validator.
    Validates 0x-prefixed 40-hex addresses, EIP-55 mixed-case checksums,
    and 66-character transaction hashes locally with zero external network requests.
    Strictly detects and rejects private keys and seed phrases.
    """

    metadata = OSINTToolMetadata(
        name="ethereum_format",
        display_name="Local Ethereum / EVM Format Validator (EIP-55)",
        description="Local cryptographic verification of Ethereum and EVM-compatible address formats, EIP-55 checksums, and transaction hashes.",
        supported_inputs=["crypto_address", "transaction_hash", "crypto"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=300,
        default_cache_ttl=86400,
        terms_url="https://eips.ethereum.org/EIPS/eip-55",
        privacy_notes="100% local validation. Zero wallet data transmitted externally.",
        limitations_disclaimer="Syntactic validation confirms cryptographic formatting only. It does not confirm address balance, smart contract code, or the identity of any person.",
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
        if tx_val.is_valid and tx_val.chain == "ethereum":
            masked = mask_crypto_address(raw_val)
            limitations = [
                self.metadata.limitations_disclaimer,
                "Transaction hash syntax valid; query public explorer to verify block confirmation and gas.",
            ]
            res = CryptoLookupResult(
                original_input_type=tool_input.input_type,
                normalized_value=raw_val,
                masked_value=masked,
                chain="ethereum",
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
                source_url="local://ethereum_format",
                source_domain="ethereum_network",
                source_type="crypto_validation",
                title=f"EVM Transaction Hash: {masked}",
                snippet_or_excerpt=f"Valid EVM 0x-prefixed 64-hex transaction hash format: {masked}",
                raw_data=res.model_dump(),
                normalized_fields={
                    "chain": "ethereum",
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

        # 3. Check if EVM address
        addr_val = validate_evm_address(raw_val)
        if addr_val.is_valid:
            masked = mask_crypto_address(raw_val)
            checksum_note = (
                "Valid EIP-55 mixed-case checksum"
                if addr_val.is_checksum_valid
                else (
                    "Checksum mismatch"
                    if addr_val.has_checksum
                    else "Unchecksummed all-lowercase/all-uppercase"
                )
            )
            limitations = [
                self.metadata.limitations_disclaimer,
                f"Address conforms to EVM 40-hex format ({checksum_note}).",
            ]
            res = CryptoLookupResult(
                original_input_type=tool_input.input_type,
                normalized_value=raw_val,
                masked_value=masked,
                chain="ethereum",
                network="mainnet",
                address_valid=True,
                transaction_hash_valid=False,
                source="local_format_validator",
                provider=self.metadata.name,
                confidence="high",
                limitations=limitations,
                status="success",
            )
            ev = OSINTEvidenceData(
                source_url="local://ethereum_format",
                source_domain="ethereum_network",
                source_type="crypto_validation",
                title=f"EVM Address Format: {masked}",
                snippet_or_excerpt=f"Address: {masked} | Chain: Ethereum/EVM | Checksum: {checksum_note}",
                raw_data=res.model_dump(),
                normalized_fields={
                    "chain": "ethereum",
                    "address": raw_val,
                    "masked_address": masked,
                    "is_checksum_valid": addr_val.is_checksum_valid,
                    "has_checksum": addr_val.has_checksum,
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
            or "Input is not a recognized Ethereum/EVM address or transaction hash.",
            disclaimer=self.metadata.limitations_disclaimer,
        )

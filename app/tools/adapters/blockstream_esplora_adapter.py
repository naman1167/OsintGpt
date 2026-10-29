import datetime
from typing import Any

import httpx

from app.config import settings
from app.core.crypto_validation import (
    is_private_key_or_seed_phrase,
    mask_crypto_address,
    validate_bitcoin_address,
    validate_crypto_tx_hash,
)
from app.tools.adapters.blockchain_explorer_adapter import ReadOnlyBlockchainExplorerAdapter
from app.tools.adapters.cache import get_osint_cached_response, set_osint_cached_response
from app.tools.adapters.crypto_format_base import CryptoLookupResult, TransactionSummary
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
)


class BlockstreamEsploraAdapter(ReadOnlyBlockchainExplorerAdapter):
    """
    Defensive, read-only public Bitcoin blockchain explorer adapter using Blockstream Esplora API.
    Retrieves public address balances, transaction counts, and block confirmation timestamps
    with zero wallet access, zero transaction signing, and zero broadcasting.
    """

    metadata = OSINTToolMetadata(
        name="blockstream_esplora",
        display_name="Blockstream Esplora (Bitcoin Public Ledger)",
        description="Passive read-only query of public Bitcoin ledger metadata (confirmed balance, transaction count, timestamps) via official Esplora API.",
        supported_inputs=["crypto_address", "transaction_hash", "crypto"],
        risk_level="medium",
        required_api_keys=[],
        rate_limit_per_minute=60,
        default_cache_ttl=3600,
        terms_url="https://github.com/Blockstream/esplora/blob/master/API.md",
        privacy_notes="Queries exact public Bitcoin address or transaction hash against public ledger. Zero private keys, zero transaction broadcasting.",
        limitations_disclaimer="Blockchain data is public ledger metadata. It does not prove who controls an address, who made a transaction, or whether an address owner committed fraud.",
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        # 1. Check enabled state
        if not getattr(settings, "ENABLE_BLOCKSTREAM", False):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="disabled",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message="Blockstream Esplora explorer is disabled. Enable ENABLE_BLOCKSTREAM=true in settings.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 2. Check confirmation gate
        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="confirmation_required",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message="User confirmation is required before querying public blockchain explorers.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 3. Private material security check
        is_private, reason = is_private_key_or_seed_phrase(raw_val)
        if is_private:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="private_material_rejected",
                input_type=tool_input.input_type,
                input_value="[REDACTED_PRIVATE_MATERIAL]",
                error_message=f"Private material rejected: {reason}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 4. Check if transaction hash
        tx_val = validate_crypto_tx_hash(raw_val)
        if tx_val.is_valid and tx_val.chain == "bitcoin":
            lookup_res = await self.lookup_transaction(raw_val, tool_input)
            return self._build_output(tool_input, lookup_res)

        # 5. Check if Bitcoin address
        addr_val = validate_bitcoin_address(raw_val)
        if addr_val.is_valid:
            lookup_res = await self.lookup_address(raw_val, tool_input)
            return self._build_output(tool_input, lookup_res)

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status="invalid_input",
            input_type=tool_input.input_type,
            input_value=raw_val,
            error_message="Input is not a valid Bitcoin address or transaction hash.",
            disclaimer=self.metadata.limitations_disclaimer,
        )

    async def lookup_address(self, address: str, tool_input: OSINTToolInput) -> CryptoLookupResult:
        masked = mask_crypto_address(address)
        cache_key = f"esplora:address:{address.lower()}"
        cached_data = get_osint_cached_response(cache_key, settings.SEARCH_CACHE_TTL)

        base_url = getattr(settings, "BLOCKSTREAM_API_URL", "https://blockstream.info/api")

        if cached_data is None:
            # Query address stats
            addr_url = f"{base_url}/address/{address}"
            txs_url = f"{base_url}/address/{address}/txs"

            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(
                        addr_url,
                        headers={"User-Agent": "FraudTrace-OSINT/1.0 (Passive Explorer Lookup)"},
                    )
                    if resp.status_code == 429:
                        return CryptoLookupResult(
                            original_input_type="crypto_address",
                            normalized_value=address,
                            masked_value=masked,
                            chain="bitcoin",
                            network="mainnet",
                            source=addr_url,
                            provider=self.metadata.name,
                            status="rate_limited",
                            limitations=[self.metadata.limitations_disclaimer],
                        )
                    elif resp.status_code == 404:
                        # Address not seen on-chain yet
                        data = {
                            "chain_stats": {"funded_txo_sum": 0, "spent_txo_sum": 0, "tx_count": 0}
                        }
                        recent_txs: list[dict[str, Any]] = []
                    elif resp.status_code == 200:
                        data = resp.json()
                        # Query recent transactions
                        tx_resp = await client.get(
                            txs_url,
                            headers={
                                "User-Agent": "FraudTrace-OSINT/1.0 (Passive Explorer Lookup)"
                            },
                        )
                        recent_txs = tx_resp.json() if tx_resp.status_code == 200 else []
                    else:
                        return CryptoLookupResult(
                            original_input_type="crypto_address",
                            normalized_value=address,
                            masked_value=masked,
                            chain="bitcoin",
                            network="mainnet",
                            source=addr_url,
                            provider=self.metadata.name,
                            status="error",
                            limitations=[f"Explorer returned HTTP {resp.status_code}."],
                        )

                    cached_payload = {"address_data": data, "txs_data": recent_txs}
                    set_osint_cached_response(cache_key, self.metadata.name, cached_payload)
                    cached_data = cached_payload

            except httpx.TimeoutException:
                return CryptoLookupResult(
                    original_input_type="crypto_address",
                    normalized_value=address,
                    masked_value=masked,
                    chain="bitcoin",
                    network="mainnet",
                    source=addr_url,
                    provider=self.metadata.name,
                    status="timeout",
                    limitations=["Explorer request timed out."],
                )
            except Exception as e:
                return CryptoLookupResult(
                    original_input_type="crypto_address",
                    normalized_value=address,
                    masked_value=masked,
                    chain="bitcoin",
                    network="mainnet",
                    source=addr_url,
                    provider=self.metadata.name,
                    status="error",
                    limitations=[f"Network error querying explorer: {e!s}"],
                )

        # Parse cached or fetched data
        if not isinstance(cached_data, dict):
            cached_data = {}
        addr_info: dict[str, Any] = cached_data.get("address_data", {})
        txs_list: list[Any] = cached_data.get("txs_data", [])

        chain_stats: dict[str, Any] = addr_info.get("chain_stats", {})
        funded = chain_stats.get("funded_txo_sum", 0)
        spent = chain_stats.get("spent_txo_sum", 0)
        tx_count = chain_stats.get("tx_count", 0)
        balance_sats = max(0, funded - spent)
        balance_btc = f"{balance_sats / 100_000_000:.8f} BTC"

        max_tx_display = getattr(settings, "MAX_CRYPTO_TRANSACTIONS_DISPLAY", 5)
        tx_summaries: list[TransactionSummary] = []
        for tx in txs_list[:max_tx_display]:
            if not isinstance(tx, dict):
                continue
            status_obj: dict[str, Any] = tx.get("status", {})
            block_time_val = status_obj.get("block_time")
            iso_time = (
                datetime.datetime.fromtimestamp(block_time_val, datetime.UTC).isoformat()
                if block_time_val
                else None
            )
            tx_summaries.append(
                TransactionSummary(
                    txid=tx.get("txid", "unknown"),
                    block_height=status_obj.get("block_height"),
                    block_time=iso_time,
                    fee_satoshis=tx.get("fee"),
                    confirmed=status_obj.get("confirmed", False),
                )
            )

        limitations = [
            self.metadata.limitations_disclaimer,
            f"Public explorer metadata from {base_url}. Displays confirmed on-chain activity only.",
        ]

        return CryptoLookupResult(
            original_input_type="crypto_address",
            normalized_value=address,
            masked_value=masked,
            chain="bitcoin",
            network="mainnet",
            address_valid=True,
            transaction_hash_valid=False,
            balance=balance_btc,
            balance_satoshis=balance_sats,
            transaction_count=tx_count,
            transaction_summary=tx_summaries,
            source=f"{base_url}/address/{address}",
            provider=self.metadata.name,
            confidence="high",
            limitations=limitations,
            status="success",
        )

    async def lookup_transaction(
        self, tx_hash: str, tool_input: OSINTToolInput
    ) -> CryptoLookupResult:
        masked = mask_crypto_address(tx_hash)
        cache_key = f"esplora:tx:{tx_hash.lower()}"
        cached_data = get_osint_cached_response(cache_key, settings.SEARCH_CACHE_TTL)
        base_url = getattr(settings, "BLOCKSTREAM_API_URL", "https://blockstream.info/api")

        if cached_data is None:
            tx_url = f"{base_url}/tx/{tx_hash}"
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(
                        tx_url,
                        headers={"User-Agent": "FraudTrace-OSINT/1.0 (Passive Explorer Lookup)"},
                    )
                    if resp.status_code == 429:
                        return CryptoLookupResult(
                            original_input_type="transaction_hash",
                            normalized_value=tx_hash,
                            masked_value=masked,
                            chain="bitcoin",
                            network="mainnet",
                            source=tx_url,
                            provider=self.metadata.name,
                            status="rate_limited",
                            limitations=[self.metadata.limitations_disclaimer],
                        )
                    elif resp.status_code == 404:
                        return CryptoLookupResult(
                            original_input_type="transaction_hash",
                            normalized_value=tx_hash,
                            masked_value=masked,
                            chain="bitcoin",
                            network="mainnet",
                            source=tx_url,
                            provider=self.metadata.name,
                            status="partial",
                            limitations=[
                                "Transaction not found in public mempool or blockchain blocks."
                            ],
                        )
                    elif resp.status_code == 200:
                        cached_data = resp.json()
                        set_osint_cached_response(cache_key, self.metadata.name, cached_data)
                    else:
                        return CryptoLookupResult(
                            original_input_type="transaction_hash",
                            normalized_value=tx_hash,
                            masked_value=masked,
                            chain="bitcoin",
                            network="mainnet",
                            source=tx_url,
                            provider=self.metadata.name,
                            status="error",
                            limitations=[f"Explorer returned HTTP {resp.status_code}."],
                        )
            except Exception as e:
                return CryptoLookupResult(
                    original_input_type="transaction_hash",
                    normalized_value=tx_hash,
                    masked_value=masked,
                    chain="bitcoin",
                    network="mainnet",
                    source=tx_url,
                    provider=self.metadata.name,
                    status="error",
                    limitations=[f"Network error querying explorer: {e!s}"],
                )

        status_obj = cached_data.get("status", {})
        block_time_val = status_obj.get("block_time")
        iso_time = (
            datetime.datetime.fromtimestamp(block_time_val, datetime.UTC).isoformat()
            if block_time_val
            else None
        )

        tx_summary = TransactionSummary(
            txid=cached_data.get("txid", tx_hash),
            block_height=status_obj.get("block_height"),
            block_time=iso_time,
            fee_satoshis=cached_data.get("fee"),
            confirmed=status_obj.get("confirmed", False),
        )

        limitations = [
            self.metadata.limitations_disclaimer,
            f"Public transaction confirmation metadata from {base_url}.",
        ]

        return CryptoLookupResult(
            original_input_type="transaction_hash",
            normalized_value=tx_hash,
            masked_value=masked,
            chain="bitcoin",
            network="mainnet",
            address_valid=False,
            transaction_hash_valid=True,
            transaction_summary=[tx_summary],
            first_seen=iso_time,
            source=f"{base_url}/tx/{tx_hash}",
            provider=self.metadata.name,
            confidence="high",
            limitations=limitations,
            status="success",
        )

    def _build_output(self, tool_input: OSINTToolInput, res: CryptoLookupResult) -> OSINTToolOutput:
        if res.status != "success" and res.status != "partial":
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status=res.status,
                input_type=tool_input.input_type,
                input_value=res.masked_value,
                error_message="; ".join(res.limitations),
                disclaimer=self.metadata.limitations_disclaimer,
            )

        snippet = (
            f"Bitcoin Address: {res.masked_value} | Balance: {res.balance or '0.00000000 BTC'} | "
            f"Transactions: {res.transaction_count or 0}"
            if res.address_valid
            else f"Bitcoin Transaction: {res.masked_value} | Confirmed: {res.transaction_summary[0].confirmed if res.transaction_summary else False}"
        )

        ev = OSINTEvidenceData(
            source_url=res.source,
            source_domain="blockstream.info",
            source_type="blockchain_ledger",
            title=f"Bitcoin Public Ledger: {res.masked_value}",
            snippet_or_excerpt=snippet,
            raw_data=res.model_dump(),
            normalized_fields={
                "chain": res.chain,
                "network": res.network,
                "target": res.normalized_value,
                "masked_target": res.masked_value,
                "balance": res.balance,
                "balance_satoshis": res.balance_satoshis,
                "transaction_count": res.transaction_count,
            },
            confidence=res.confidence,
            limitations=res.limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status=res.status,
            input_type=tool_input.input_type,
            input_value=res.masked_value,
            evidence_items=[ev],
            cached=False,
            disclaimer=self.metadata.limitations_disclaimer,
        )

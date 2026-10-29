"""
OpenTrace Local — Blockchair / BTC.com Bitcoin Ledger API Provider.

Queries public Bitcoin wallet balances and transaction counts from Blockchair or BTC.com APIs.
Strict constraints:
- Public blockchain ledger data only.
- Never deanonymizes wallet owners or claims identity ownership.
- identity_claim=False invariant strictly enforced.
"""

from __future__ import annotations

import logging

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


class BlockchainLedgerProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="blockchain_ledger",
        name="Blockchair & BTC.com Ledger Explorer",
        category="blockchain",
        supported_indicators=["crypto_address"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://blockchair.com/api/docs",
        terms_url="https://blockchair.com/terms",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries public Bitcoin blockchain ledger. Does not contain identity records.",
        limitations="Public ledger balance and transaction counts only; does not establish beneficial ownership.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(
            (settings.BLOCKCHAIR_API_KEY and len(settings.BLOCKCHAIR_API_KEY.strip()) > 5)
            or (settings.BTC_COM_API_KEY and len(settings.BTC_COM_API_KEY.strip()) > 5)
        )

    async def health_check(self) -> bool:
        return self.is_configured()

    async def query(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        if not self.is_configured():
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="blockchain_ledger",
                    category="crypto",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="Blockchain ledger API key not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        addr = indicator_value.strip()
        if not (addr.startswith("1") or addr.startswith("3") or addr.startswith("bc1")):
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="blockchain_ledger",
                    category="crypto",
                    input_type=indicator_type,
                    input_hash=compute_sha256(addr),
                    status="empty",
                    observed_value=f"Blockchain ledger skipped: '{addr}' is not a standard Bitcoin address (1/3/bc1).",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        url = f"https://api.blockchair.com/bitcoin/dashboards/address/{addr}"
        params = {}
        if settings.BLOCKCHAIR_API_KEY:
            params["key"] = settings.BLOCKCHAIR_API_KEY

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    data = resp.json().get("data", {}).get(addr, {})
                    address_info = data.get("address", {})
                    balance_sats = address_info.get("balance", 0)
                    tx_count = address_info.get("transaction_count", 0)
                    btc_balance = balance_sats / 10**8

                    summary = (
                        f"Bitcoin public address '{addr[:8]}...{addr[-4:]}' balance: {btc_balance:.8f} BTC "
                        f"across {tx_count} transactions."
                    )
                    ev = EvidenceItem(
                        type="metadata",
                        value=f"Balance: {btc_balance:.8f} BTC",
                        source=f"https://blockchair.com/bitcoin/address/{addr}",
                    )
                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="blockchain_ledger",
                            category="crypto",
                            input_type=indicator_type,
                            input_hash=compute_sha256(addr),
                            status="success",
                            observed_value=summary,
                            confidence_label="observed",
                            evidence=[ev],
                            identity_claim=False,
                        )
                    ]
        except Exception as exc:
            logger.error("[BlockchainLedger] Query error: %s", exc)

        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="blockchain_ledger",
                category="crypto",
                input_type=indicator_type,
                input_hash=compute_sha256(addr),
                status="error",
                observed_value=f"Blockchain ledger query for address '{addr}' was unsuccessful.",
                confidence_label="unverified",
                identity_claim=False,
            )
        ]

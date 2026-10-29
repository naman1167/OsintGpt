"""
OpenTrace Local — Etherscan Ethereum Ledger API Provider.

Queries public Ethereum wallet balances and recent transactions.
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


class EtherscanProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="etherscan",
        name="Etherscan Ethereum Ledger Explorer",
        category="blockchain",
        supported_indicators=["crypto_address"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://docs.etherscan.io/",
        terms_url="https://etherscan.io/terms",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries public Ethereum blockchain ledger. Does not contain identity records.",
        limitations="Public ledger balance and transaction counts only; does not establish beneficial ownership.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(settings.ETHERSCAN_API_KEY and len(settings.ETHERSCAN_API_KEY.strip()) > 5)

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
                    provider="etherscan",
                    category="crypto",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="Etherscan API key not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        addr = indicator_value.strip()
        if not addr.startswith("0x") or len(addr) != 42:
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="etherscan",
                    category="crypto",
                    input_type=indicator_type,
                    input_hash=compute_sha256(addr),
                    status="empty",
                    observed_value=f"Etherscan skipped: '{addr}' is not a valid 42-character Ethereum 0x address.",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        url = "https://api.etherscan.io/api"
        params = {
            "module": "account",
            "action": "balance",
            "address": addr,
            "tag": "latest",
            "apikey": settings.ETHERSCAN_API_KEY or "",
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    status = data.get("status")
                    result_wei = data.get("result", "0")
                    if status == "1":
                        eth_balance = int(result_wei) / 10**18
                        summary = f"Ethereum public address '{addr[:8]}...{addr[-4:]}' balance: {eth_balance:.6f} ETH."
                        ev = EvidenceItem(
                            type="metadata",
                            value=f"Balance: {eth_balance:.6f} ETH",
                            source=f"https://etherscan.io/address/{addr}",
                        )
                        return [
                            NormalizedFinding(
                                investigation_id=investigation_id,
                                indicator_id=indicator_id,
                                provider="etherscan",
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
            logger.error("[Etherscan] Query error: %s", exc)

        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="etherscan",
                category="crypto",
                input_type=indicator_type,
                input_hash=compute_sha256(addr),
                status="error",
                observed_value=f"Etherscan query for address '{addr}' was unsuccessful.",
                confidence_label="unverified",
                identity_claim=False,
            )
        ]

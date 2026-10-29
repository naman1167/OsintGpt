import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.tools.osint_base import OSINTStatus


class TransactionSummary(BaseModel):
    txid: str = Field(..., description="Public transaction hash identifier")
    block_height: int | None = Field(
        default=None, description="Block height containing transaction"
    )
    block_time: str | None = Field(default=None, description="ISO timestamp of the block")
    fee_satoshis: int | None = Field(
        default=None, description="Network transaction fee in satoshis"
    )
    confirmed: bool = Field(
        default=False, description="Whether transaction has at least 1 confirmation"
    )
    value_transferred: str | None = Field(
        default=None, description="Estimated total value transferred in primary currency unit"
    )


class CryptoAbuseReportSummary(BaseModel):
    source: str = Field(..., description="Name of the abuse reporting database")
    report_count: int = Field(default=0, description="Total reports indexed")
    first_reported: str | None = None
    last_reported: str | None = None
    sample_categories: list[str] = Field(default_factory=list)
    disclaimer: str = Field(
        default="Scam reports represent unverified crowdsourced submissions and do not establish legal ownership or guilt."
    )


class CryptoLookupResult(BaseModel):
    original_input_type: str = Field(
        ..., description="Input category passed: crypto_address or transaction_hash"
    )
    normalized_value: str = Field(..., description="Sanitized and validated address or hash")
    masked_value: str = Field(..., description="Masked representation for logs/UI")
    chain: Literal["bitcoin", "ethereum", "unknown"] = "unknown"
    network: Literal["mainnet", "testnet", "regtest", "unknown"] = "unknown"
    address_valid: bool = False
    transaction_hash_valid: bool = False
    balance: str | None = None
    balance_satoshis: int | None = None
    transaction_count: int | None = None
    first_seen: str | None = None
    last_seen: str | None = None
    transaction_summary: list[TransactionSummary] = Field(default_factory=list)
    abuse_reports: CryptoAbuseReportSummary | None = None
    source: str = "local"
    provider: str
    retrieved_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )
    confidence: Literal["low", "medium", "high"] = "high"
    limitations: list[str] = Field(default_factory=list)
    status: OSINTStatus = "success"

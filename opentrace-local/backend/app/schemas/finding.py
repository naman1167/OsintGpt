"""
OpenTrace Local — Finding & Evidence Schemas.

Enforces deterministic confidence labels and strict identity_claim=False invariant.
"""

from __future__ import annotations

import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ConfidenceLabel = Literal[
    "observed",
    "corroborated",
    "possible_lead",
    "unverified",
    "contradicted",
]

EvidenceType = Literal[
    "url",
    "api_response",
    "file_hash",
    "screenshot",
    "metadata",
    "local_tool_output",
]


class EvidenceItem(BaseModel):
    """Specific verifiable evidence fragment backing a finding."""

    type: EvidenceType
    value: str = Field(description="Redacted observation or hash value")
    source: str = Field(description="Source URL, tool name, or API provider")
    captured_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )


class NormalizedFinding(BaseModel):
    """
    Standardized finding schema for all tools and providers.
    Guarantees zero overreaching identity assertions.
    """

    id: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).strftime("%Y%m%d%H%M%S%f")[:18]
    )
    investigation_id: str
    indicator_id: str
    provider: str
    category: str = Field(
        description="Category: username, email, phone, domain, url, ip, image, crypto, archive, news"
    )
    input_type: str
    input_hash: str = Field(description="SHA-256 hash of the input clue")
    status: Literal["success", "empty", "error", "not_configured", "rate_limited", "disabled"] = (
        "success"
    )
    observed_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )
    source_url: str = Field(default="", description="Direct public URL where finding was observed")
    observed_value: str = Field(default="", description="Redacted factual value observed")
    data: dict[str, Any] = Field(
        default_factory=dict, description="Structured provider finding details"
    )
    evidence: list[EvidenceItem] = Field(default_factory=list)
    confidence_label: ConfidenceLabel = "unverified"
    confidence_reason: str = Field(
        default="", description="Deterministic explanation of assigned confidence label"
    )
    warnings: list[str] = Field(default_factory=list)
    identity_claim: bool = Field(
        default=False,
        frozen=True,
        description="Hard invariant: technical observations NEVER assert verified legal identity",
    )


class FindingResponse(NormalizedFinding):
    pass

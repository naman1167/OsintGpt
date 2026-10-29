"""
OpenTrace Local — Scan Planning & Execution Schemas.

Enforces three distinct scan modes:
- Offline evidence analysis (zero network)
- Local-tools scan (Sherlock, Maigret subprocesses)
- Approved external scan (Wayback, VirusTotal, URLScan with explicit approval gate)
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ScanMode = Literal[
    "Offline evidence analysis",
    "Local-tools scan",
    "Approved external scan",
]


class ScanPlanItem(BaseModel):
    """A proposed investigative tool execution step."""

    id: str
    tool_or_provider_id: str
    name: str
    type: Literal["local_tool", "external_api"]
    indicator_id: str
    indicator_type: str
    indicator_masked: str
    requires_network: bool
    requires_api_key: bool
    is_key_configured: bool
    expected_requests: int = 1
    visibility_warning: str | None = None
    third_party_sharing_warning: str | None = None
    relevance_reason: str


class ScanPlanResponse(BaseModel):
    investigation_id: str
    scan_mode: ScanMode
    total_steps: int
    steps: list[ScanPlanItem]
    requires_approval: bool
    estimated_duration_seconds: int
    warnings: list[str] = Field(default_factory=list)


class ScanApprovalRequest(BaseModel):
    """User submission approving a proposed scan plan."""

    investigation_id: str | None = None
    approved_step_ids: list[str]
    scan_mode: ScanMode
    confirmed_lawful_authorization: bool = Field(
        default=False,
        description="Must be True for external or active scans",
    )

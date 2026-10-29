"""
Data models for the Dork Knowledge Base & Safe Query Chaining engine.
"""

from __future__ import annotations

import datetime
import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

DorkSourceType = Literal[
    "github_repo",
    "github_file",
    "article",
    "official_documentation",
    "search_engine_reference",
    "unknown",
]

DorkSafetyStatus = Literal[
    "safe",
    "blocked_sensitive",
    "blocked_exploitative",
    "blocked_private_targeting",
    "catalogue_only",
    "manual_review_required",
]

DorkCategory = Literal[
    "username_search",
    "public_profile",
    "domain_search",
    "url_search",
    "document_search",
    "archive_search",
    "repository_search",
    "fraud_report_search",
    "sensitive_data",
    "exploit_testing",
    "admin_discovery",
    "person_targeting",
    "unknown",
]


class DorkSource(BaseModel):
    """Catalogued source from which dork templates or references are derived."""

    source_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    source_url: str
    source_type: DorkSourceType = "unknown"
    title: str = ""
    repository: str = ""
    revision_or_commit: str = "main"
    license: str = "Unknown"
    retrieved_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )
    content_hash: str = ""
    review_status: Literal["verified", "unverified", "blocked", "catalogue_only"] = "unverified"
    notes: str = ""


class DorkTemplate(BaseModel):
    """Dork search template with security classification and placeholder requirements."""

    dork_id: str = Field(default_factory=lambda: f"DORK-{str(uuid.uuid4())[:8].upper()}")
    source_id: str = ""
    category: DorkCategory = "unknown"
    engine: str = "google"  # google, bing, github, general
    template: str
    placeholders: list[str] = Field(default_factory=list)
    description: str = ""
    intended_use: str = ""
    risk_level: Literal["low", "medium", "high"] = "low"
    safety_status: DorkSafetyStatus = "safe"
    allowed_target_types: list[str] = Field(default_factory=list)  # username, domain, url, etc.
    requires_authorization: bool = False
    requires_confirmation: bool = False
    external_destination: str = "Public Search Engine Index"
    source_url: str = ""
    source_revision: str = "main"
    last_reviewed_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )
    enabled: bool = True


class QueryExecution(BaseModel):
    """Audit log entry for an executed or evaluated dork query."""

    query_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    case_id: int | None = None
    dork_id: str
    rendered_query: str
    target_type: str
    masked_target_hash: str
    search_provider: str = "mock"
    executed_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )
    status: Literal["success", "partial", "blocked", "error", "skipped", "not_configured"] = (
        "success"
    )
    result_count: int = 0
    evidence_ids: list[str] = Field(default_factory=list)
    source_url: str = ""
    reason: str = ""


class ClassificationResult(BaseModel):
    """Result of deterministic classification of a raw dork query or template."""

    category: DorkCategory
    safety_status: DorkSafetyStatus
    risk_level: Literal["low", "medium", "high"]
    blocked_keywords: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    safe_to_execute: bool = False


class DorkExecutionOutput(BaseModel):
    """Output bundle from executing a safe dork query through an approved provider."""

    query: str
    dork_id: str
    status: str
    provider_name: str
    results: list[dict[str, Any]] = Field(default_factory=list)
    disclaimer: str = (
        "This result is a public indexed reference to the supplied clue. "
        "It does not prove that the referenced account, page, or person belongs to the target."
    )
    evidence_count: int = 0
    error_message: str | None = None

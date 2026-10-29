"""
Base schemas and data models for Email / Username / Public Social Profile Correlation.
"""

import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.tools.osint_base import OSINTStatus

RelationshipType = Literal[
    "exact_username_match",
    "variant_username_match",
    "public_url_reference",
    "same_source_reference",
    "same_image_hash",
    "possible_association",
    "contradiction",
]

VerificationStatus = Literal["unverified", "reviewed", "approved", "rejected"]

ConfidenceLevel = Literal["low", "medium", "high"]

_LIMITATIONS = [
    "A username or profile match is an investigative lead, NOT proof of real-world identity.",
    "Usernames can be registered by different people on different platforms.",
    "Confidence levels reflect automated signal strength and must be verified by a human analyst.",
    "Conflicting evidence or unverified profiles must be noted in investigation reports.",
]


class SocialProfileMatch(BaseModel):
    """Structured representation of a public social profile finding."""

    platform: str = Field(..., description="Target platform name (e.g. GitHub, Instagram, X)")
    canonical_username: str = Field(..., description="Normalized target username")
    profile_url: str = Field(..., description="Public profile URL")
    status: Literal["found", "not_found", "blocked", "error", "not_checked"] = Field(
        ..., description="Check status"
    )
    status_code: int | None = Field(default=None, description="HTTP status code if checked")
    response_time_ms: float | None = Field(
        default=None, description="Check duration in milliseconds"
    )
    title: str | None = Field(default=None, description="Extracted profile title")
    snippet: str | None = Field(default=None, description="Extracted profile snippet")
    evidence_url: str | None = Field(default=None, description="Reference URL")
    error_reason: str | None = Field(default=None, description="Error or block details")


class SocialCorrelationResult(BaseModel):
    """Aggregated correlation finding combining username variants and profile signals."""

    canonical_username: str = Field(..., description="Primary normalized username")
    variant: str = Field(..., description="Specific username variant evaluated")
    platform: str = Field(..., description="Social platform or service name")
    profile_url: str = Field(..., description="Public profile URL")
    source_url: str = Field(..., description="Evidence source URL")
    source_type: str = Field(
        default="social_profile_correlation", description="Category classification"
    )
    title: str = Field(default="", description="Evidence title")
    snippet: str = Field(default="", description="Evidence text excerpt")
    retrieved_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )
    relationship_type: RelationshipType = Field(
        ..., description="Evidence relationship classification"
    )
    reason: str = Field(..., description="Explanation of why relationship was assigned")
    confidence: ConfidenceLevel = Field(default="low", description="Assigned confidence level")
    verification_status: VerificationStatus = Field(
        default="unverified", description="Human review status"
    )
    analyst_notes: str | None = Field(default=None, description="Analyst review notes")
    limitations: list[str] = Field(default_factory=lambda: list(_LIMITATIONS))
    status: OSINTStatus = "success"
    raw_data: dict[str, Any] = Field(default_factory=dict)

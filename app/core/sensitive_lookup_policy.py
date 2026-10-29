"""
Authorization & Consent Policy Engine for Sensitive Lookups.

Enforces case authorization and consent gates before executing breach-notification lookups.

ALLOWED AUTHORIZATION SCOPES:
- own_account: Investigator/subject owns the email account
- authorized_incident_response: Authorized corporate/organization incident response
- victim_assistance: Victim assistance with explicit written consent
- training_lab: Security research or training lab environment

POLICY:
- Store authorization acknowledgement metadata only (never sensitive proof documents).
- Enforce single-email lookup per call (reject bulk lists).
- Enforce per-case query budget (default max 5 queries).
"""

import datetime
from typing import Literal

from pydantic import BaseModel, Field

AuthorizationScope = Literal[
    "own_account",
    "authorized_incident_response",
    "victim_assistance",
    "training_lab",
]

_ALLOWED_SCOPES: set[AuthorizationScope] = {
    "own_account",
    "authorized_incident_response",
    "victim_assistance",
    "training_lab",
}


class AuthorizationValidationResult(BaseModel):
    """Result of authorization scope and query budget validation."""

    is_valid: bool = False
    scope: AuthorizationScope | None = None
    acknowledged_at: str | None = None
    error_message: str | None = None


class AuthorizationRecord(BaseModel):
    """Metadata record of case authorization (stored without proof files)."""

    scope: AuthorizationScope
    email_hash: str = Field(..., description="SHA-256 hash of authorized email")
    acknowledged_by_user: bool = True
    acknowledged_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )


def validate_lookup_authorization(
    scope: str | None,
    email: str,
    query_count: int = 0,
    max_queries: int = 5,
) -> AuthorizationValidationResult:
    """
    Validates case authorization scope, single-email constraint, and per-case budget.
    """
    val_email = email.strip()
    if not val_email:
        return AuthorizationValidationResult(
            is_valid=False, error_message="Email address is required for lookup."
        )

    # 1. Single email constraint (no comma or space separated list)
    if "," in val_email or ";" in val_email or " " in val_email:
        return AuthorizationValidationResult(
            is_valid=False,
            error_message="Bulk or multi-email searching is prohibited. Submit one email address at a time.",
        )

    # 2. Scope validation
    if not scope or scope not in _ALLOWED_SCOPES:
        return AuthorizationValidationResult(
            is_valid=False,
            error_message=(
                "Authorization scope is required. Select one: 'own_account', "
                "'authorized_incident_response', 'victim_assistance', or 'training_lab'."
            ),
        )

    # 3. Query budget enforcement
    if query_count >= max_queries:
        return AuthorizationValidationResult(
            is_valid=False,
            error_message=f"Per-case breach lookup budget reached ({max_queries} queries max).",
        )

    return AuthorizationValidationResult(
        is_valid=True,
        scope=scope,
        acknowledged_at=datetime.datetime.now(datetime.UTC).isoformat(),
    )

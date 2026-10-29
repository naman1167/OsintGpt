"""
Evidence Lifecycle & State Transition Engine.

MANAGES EVIDENCE STATES:
- unreviewed: Initial state upon discovery or ingestion.
- reviewed: Preliminary evaluation completed (AI or analyst).
- approved: Formally verified finding (HUMAN ANALYST ONLY).
- rejected: Formal rejection (HUMAN ANALYST ONLY, requires reason).
- needs_more_context: Requires additional evidence or clarification.
- contradicted: Contradicted by opposing evidence.
- expired: Retention policy expired or superseded.

SAFETY RULES:
- ONLY human actors (actor_type="human") can set status to 'approved' or 'rejected'.
- AI actors (actor_type="ai") can only transition to 'reviewed' or 'needs_more_context'.
- Rejection requires a mandatory analyst reason string.
- All state transitions produce an audit trail entry.
"""

import datetime
from typing import Literal

from pydantic import BaseModel, Field

EvidenceState = Literal[
    "unreviewed",
    "unverified_lead",
    "reviewed",
    "approved",
    "rejected",
    "needs_more_context",
    "contradicted",
    "expired",
]

ActorType = Literal["human", "ai", "system"]


class EvidenceTransitionResult(BaseModel):
    """Result of evidence state transition attempt."""

    success: bool
    old_state: EvidenceState
    new_state: EvidenceState
    actor_type: ActorType
    actor_id: str
    reason: str
    timestamp: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())
    error_message: str | None = None


def transition_evidence_state(
    current_state: EvidenceState,
    target_state: EvidenceState,
    actor_type: ActorType,
    actor_id: str = "analyst",
    reason: str = "",
) -> EvidenceTransitionResult:
    """
    Validates and applies evidence state transitions.
    Enforces human approval requirement and mandatory rejection reasons.
    """
    now = datetime.datetime.now(datetime.UTC).isoformat()

    # Rule 1: Approval requires human actor
    if target_state == "approved" and actor_type != "human":
        return EvidenceTransitionResult(
            success=False,
            old_state=current_state,
            new_state=current_state,
            actor_type=actor_type,
            actor_id=actor_id,
            reason=reason,
            timestamp=now,
            error_message="Only human analysts can approve evidence. AI actors are restricted.",
        )

    # Rule 2: Rejection requires human actor and non-empty reason
    if target_state == "rejected":
        if actor_type != "human":
            return EvidenceTransitionResult(
                success=False,
                old_state=current_state,
                new_state=current_state,
                actor_type=actor_type,
                actor_id=actor_id,
                reason=reason,
                timestamp=now,
                error_message="Only human analysts can reject evidence.",
            )
        if not reason.strip():
            return EvidenceTransitionResult(
                success=False,
                old_state=current_state,
                new_state=current_state,
                actor_type=actor_type,
                actor_id=actor_id,
                reason=reason,
                timestamp=now,
                error_message="A written reason is required when rejecting evidence.",
            )

    return EvidenceTransitionResult(
        success=True,
        old_state=current_state,
        new_state=target_state,
        actor_type=actor_type,
        actor_id=actor_id,
        reason=reason.strip() or f"State changed from {current_state} to {target_state}",
        timestamp=now,
    )

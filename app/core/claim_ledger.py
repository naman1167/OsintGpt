"""
Claim Ledger & Assertion Verification Engine.

Maps report statements and narrative assertions directly to supporting evidence IDs.

CLASSIFICATIONS:
- fact: Verifiable factual observation backed by primary public evidence IDs.
- source_claim: Assertion reported by an external provider or third party.
- analysis: Technical assessment or inference derived from multiple observations.
- hypothesis: Potential lead or unverified working theory.
- limitation: Technical or regulatory boundary constraint.

SAFETY RULES:
- Factual claims (claim_type="fact") WITHOUT evidence_ids are REJECTED or RECLASSIFIED to 'analysis'.
- Narrative reports must refuse unsupported factual claims.
"""

import datetime
import uuid
from typing import Literal

from pydantic import BaseModel, Field

ClaimType = Literal["fact", "source_claim", "analysis", "hypothesis", "limitation"]


class Claim(BaseModel):
    """Structured report assertion linked to evidence IDs."""

    claim_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    case_id: int | str
    text: str = Field(..., description="Statement text")
    claim_type: ClaimType = Field(..., description="Classification category")
    evidence_ids: list[str] = Field(
        default_factory=list, description="IDs of backing evidence records"
    )
    confidence: Literal["low", "medium", "high"] = Field(
        default="low", description="Confidence level"
    )
    human_reviewed: bool = False
    created_at: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())


class ClaimLedger:
    """Manages statement assertions and evidence links for a case."""

    def __init__(self, case_id: int | str) -> None:
        self.case_id = case_id
        self._claims: dict[str, Claim] = {}

    def add_claim(
        self,
        text: str,
        claim_type: ClaimType,
        evidence_ids: list[str] | None = None,
        confidence: Literal["low", "medium", "high"] = "low",
        human_reviewed: bool = False,
    ) -> Claim:
        """
        Adds a claim assertion to the ledger.
        Enforces evidence linkage rule: claim_type='fact' without evidence is reclassified to 'analysis'.
        """
        clean_text = text.strip()
        ev_ids = evidence_ids or []

        # Rule: Fact claims without evidence become analysis claims
        final_type = claim_type
        if claim_type == "fact" and not ev_ids:
            final_type = "analysis"

        claim = Claim(
            case_id=self.case_id,
            text=clean_text,
            claim_type=final_type,
            evidence_ids=ev_ids,
            confidence=confidence,
            human_reviewed=human_reviewed,
        )
        self._claims[claim.claim_id] = claim
        return claim

    def get_claims(self, claim_type: ClaimType | None = None) -> list[Claim]:
        """Returns claims filtered by type."""
        claims = list(self._claims.values())
        if claim_type:
            claims = [c for c in claims if c.claim_type == claim_type]
        return claims

    def validate_report_claims(self) -> tuple[bool, list[str]]:
        """
        Validates that all factual claims in the ledger have supporting evidence IDs.
        Returns (is_valid, list_of_violations).
        """
        violations: list[str] = []
        for claim in self._claims.values():
            if claim.claim_type == "fact" and not claim.evidence_ids:
                violations.append(
                    f"Factual claim '{claim.text[:50]}…' (ID: {claim.claim_id}) lacks evidence IDs."
                )
        return len(violations) == 0, violations

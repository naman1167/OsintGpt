"""
Explainable Confidence Engine.

Evaluates evidence signals, provider types, recency, human review status, and contradictions.

BOUNDARIES & RULES:
- Username match alone: LOW confidence lead.
- Display name match: LOW confidence lead.
- Biometric/face similarity: UNSUPPORTED as identity proof.
- Single community abuse report: Source-reported claim ONLY.
- DNS / RDAP metadata: Technical observation ONLY (not identity).
- Phone carrier metadata: Numbering-plan metadata ONLY (not subscriber identity).
- Blockchain activity: Public ledger fact (not wallet owner identity).
- HIBP exposure: Exposure notification (not compromise or guilt).
- Any contradiction downgrades confidence to LOW or CONTRADICTED.
"""

from typing import Literal

from pydantic import BaseModel, Field


class ConfidenceEvaluation(BaseModel):
    """Result of confidence engine evaluation."""

    score: float = Field(..., ge=0.0, le=1.0, description="Numerical score 0.0 to 1.0")
    confidence_level: Literal["low", "medium", "high"]
    explanation: str = Field(..., description="Human-readable score explanation")
    category: str = Field(..., description="Signal classification")
    is_unsupported: bool = False
    unsupported_reason: str | None = None


def evaluate_confidence(
    signal_type: str,
    source_count: int = 1,
    is_exact: bool = True,
    has_contradiction: bool = False,
    is_human_reviewed: bool = False,
    is_user_supplied: bool = False,
) -> ConfidenceEvaluation:
    """
    Evaluates evidence confidence based on strict policy ceilings and explanation generation.
    """
    st_lower = signal_type.strip().lower()

    # Rule 1: Unsupported identity signals (face similarity alone)
    if "face" in st_lower or "biometric" in st_lower:
        return ConfidenceEvaluation(
            score=0.0,
            confidence_level="low",
            explanation="Biometric or facial similarity alone is UNSUPPORTED as proof of real-world identity.",
            category="biometric_unsupported",
            is_unsupported=True,
            unsupported_reason="Facial recognition cannot establish legal identity or ownership.",
        )

    # Rule 2: Contradictions downgrade to low
    if has_contradiction:
        return ConfidenceEvaluation(
            score=0.2,
            confidence_level="low",
            explanation="Contradictory evidence exists for this finding. Confidence downgraded to LOW.",
            category="contradiction",
        )

    # Rule 3: Technical observations (DNS, RDAP, Phone numbering)
    if any(t in st_lower for t in ("dns", "rdap", "phone_carrier", "numbering")):
        return ConfidenceEvaluation(
            score=0.4 if is_exact else 0.2,
            confidence_level="low",
            explanation="Technical network/numbering observation. Indicates infrastructure state, NOT subscriber identity.",
            category="technical_observation",
        )

    # Rule 4: Blockchain transactions
    if "blockchain" in st_lower or "crypto" in st_lower or "esplora" in st_lower:
        return ConfidenceEvaluation(
            score=0.5 if is_exact else 0.3,
            confidence_level="low",
            explanation="Public blockchain ledger fact. Confirms on-chain transaction history, NOT real-world owner identity.",
            category="blockchain_ledger_fact",
        )

    # Rule 5: Breach exposure notifications (HIBP)
    if "breach" in st_lower or "hibp" in st_lower:
        return ConfidenceEvaluation(
            score=0.3,
            confidence_level="low",
            explanation="Provider-indexed breach notification metadata. Indicates past exposure, NOT current compromise or guilt.",
            category="exposure_notification",
        )

    # Rule 6: Username / Profile correlation
    if "username" in st_lower or "social" in st_lower or "sherlock" in st_lower:
        if is_human_reviewed and source_count >= 2 and is_exact:
            return ConfidenceEvaluation(
                score=0.8,
                confidence_level="medium",
                explanation=f"Exact username match verified across {source_count} platforms with human analyst review.",
                category="verified_social_lead",
            )
        elif source_count >= 2 and is_exact:
            return ConfidenceEvaluation(
                score=0.5,
                confidence_level="medium",
                explanation=f"Exact username match across {source_count} public platforms. Lead requiring human review.",
                category="unreviewed_social_lead",
            )
        else:
            return ConfidenceEvaluation(
                score=0.3 if is_exact else 0.2,
                confidence_level="low",
                explanation="Single public username match. Investigative lead only.",
                category="single_username_lead",
            )

    # Fallback default
    return ConfidenceEvaluation(
        score=0.3 if is_exact else 0.1,
        confidence_level="low",
        explanation="Public-source observation requiring human verification.",
        category="general_lead",
    )

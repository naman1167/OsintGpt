"""
Correlation Graph & Relationship Policy Engine.

Manages evidence relationships, graph visualization, and forbidden identity claims.

ALLOWED RELATIONSHIPS:
- same_exact_username
- same_variant_username
- same_public_url
- same_domain
- same_image_hash
- same_transaction_reference
- mentions
- links_to
- contradicts
- possible_association

FORBIDDEN AUTOMATIC RELATIONSHIPS:
- same_person (Prohibited: OSINT evidence provides leads, not identity proof)
- confirmed_identity (Prohibited)
- same_owner (Prohibited)
- same_home_address (Prohibited)
- same_phone_subscriber (Prohibited)
"""

import datetime
import uuid
from typing import Literal

from pydantic import BaseModel, Field

RelationshipType = Literal[
    "same_exact_username",
    "same_variant_username",
    "same_public_url",
    "same_domain",
    "same_image_hash",
    "same_transaction_reference",
    "mentions",
    "links_to",
    "contradicts",
    "possible_association",
    "snowflake_id_match",
    "shared_avatar_hash",
    "bio_link_pivot",
    "mutual_connection",
    "tagged_in_media",
    "author_commit_match",
]

_FORBIDDEN_RELATIONSHIPS = {
    "same_person",
    "confirmed_identity",
    "same_owner",
    "same_home_address",
    "same_phone_subscriber",
}


class Relationship(BaseModel):
    """Edge linking two evidence items in the correlation graph."""

    relationship_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    case_id: int | str
    from_evidence_id: str
    to_evidence_id: str
    relationship_type: RelationshipType
    reason: str = Field(..., description="Written rationale for relationship")
    confidence: Literal["low", "medium", "high"] = "low"
    human_verified: bool = False
    created_at: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())
    status: Literal["active", "rejected", "contradicted"] = "active"


class CorrelationGraph:
    """Correlation graph builder and export engine."""

    def __init__(self, case_id: int | str) -> None:
        self.case_id = case_id
        self._relationships: dict[str, Relationship] = {}

    def add_relationship(
        self,
        from_evidence_id: str,
        to_evidence_id: str,
        relationship_type: str,
        reason: str,
        confidence: Literal["low", "medium", "high"] = "low",
        human_verified: bool = False,
    ) -> Relationship:
        """
        Adds a relationship edge to the graph.
        Enforces forbidden relationship type checks and mandatory reasons.
        """
        rel_type_lower = relationship_type.strip().lower()

        # Rule 1: Reject forbidden identity relationships
        if rel_type_lower in _FORBIDDEN_RELATIONSHIPS:
            raise ValueError(
                f"Relationship type '{relationship_type}' is strictly forbidden. "
                "OSINT tools cannot automatically assert real-world identity or ownership."
            )

        if rel_type_lower not in RelationshipType.__args__:  # type: ignore[attr-defined]
            raise ValueError(f"Invalid relationship type '{relationship_type}'.")

        if not reason.strip():
            raise ValueError("A written reason is required when establishing a relationship.")

        rel = Relationship(
            case_id=self.case_id,
            from_evidence_id=from_evidence_id,
            to_evidence_id=to_evidence_id,
            relationship_type=rel_type_lower,  # type: ignore[arg-type]
            reason=reason.strip(),
            confidence=confidence,
            human_verified=human_verified,
        )
        self._relationships[rel.relationship_id] = rel
        return rel

    def get_relationships(self) -> list[Relationship]:
        return list(self._relationships.values())

    def export_mermaid(self) -> str:
        """Exports correlation graph to a Mermaid TD diagram string."""
        lines = ["graph TD"]
        if not self._relationships:
            lines.append("    No_Relationships[No Evidence Relationships Registered]")
            return "\n".join(lines)

        for rel in self._relationships.values():
            if rel.status != "active":
                continue
            src = rel.from_evidence_id[:8]
            dst = rel.to_evidence_id[:8]
            label = rel.relationship_type.replace("_", " ")
            lines.append(f'    E_{src} -->|"{label}"| E_{dst}')
        return "\n".join(lines)

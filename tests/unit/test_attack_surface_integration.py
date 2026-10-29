"""
Unit tests for Sinwindie Attack Surface Integration.

Validates:
1. Knowledge document retrieval across social and technical platform clue types.
2. CorrelationGraph accepts new attack surface relationship types.
3. CorrelationGraph rejects forbidden identity claims.
"""

import pytest
from app.knowledge.retriever import retrieve_for_clue_types
from app.core.correlation_graph import CorrelationGraph, RelationshipType


def test_attack_surface_retrieval():
    """Verify that every platform clue type retrieves relevant methodology chunks."""
    platforms = [
        "instagram",
        "twitter",
        "tiktok",
        "reddit",
        "linkedin",
        "github",
        "youtube",
        "discord",
        "snapchat",
        "person",
        "ip",
        "darkweb",
    ]
    for platform in platforms:
        chunks = retrieve_for_clue_types([platform])
        assert len(chunks) > 0, f"No chunks retrieved for platform: {platform}"
        headings = [c.heading for c in chunks if not c.is_policy]
        assert any("Attack Surface" in h or "Chaining" in h for h in headings), (
            f"Expected attack surface heading for {platform}, got {headings}"
        )


def test_correlation_graph_attack_surface_relationships():
    """Verify that new attack surface relationship types are accepted by the correlation graph."""
    graph = CorrelationGraph(case_id=999)

    valid_types = [
        "snowflake_id_match",
        "shared_avatar_hash",
        "bio_link_pivot",
        "mutual_connection",
        "tagged_in_media",
        "author_commit_match",
    ]

    for rel_type in valid_types:
        rel = graph.add_relationship(
            from_evidence_id="ev_source_1",
            to_evidence_id="ev_target_2",
            relationship_type=rel_type,
            reason=f"Valid test linkage using {rel_type}",
            confidence="high",
        )
        assert rel.relationship_type == rel_type


def test_correlation_graph_forbidden_identity_rejection():
    """Ensure strict rejection of forbidden identity leaps."""
    graph = CorrelationGraph(case_id=999)

    forbidden = ["same_person", "confirmed_identity", "same_owner"]
    for f_rel in forbidden:
        with pytest.raises(ValueError, match="strictly forbidden"):
            graph.add_relationship(
                from_evidence_id="ev_1",
                to_evidence_id="ev_2",
                relationship_type=f_rel,
                reason="Speculative leap",
            )

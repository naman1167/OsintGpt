"""Unit tests for correlation_graph.py — relationship edges, forbidden identity checks, and Mermaid export."""

import pytest

from app.core.correlation_graph import CorrelationGraph


class TestCorrelationGraph:
    def test_add_allowed_relationship(self) -> None:
        graph = CorrelationGraph(case_id=200)
        rel = graph.add_relationship(
            from_evidence_id="ev_001",
            to_evidence_id="ev_002",
            relationship_type="same_exact_username",
            reason="Identical username @johndoe on GitHub and Reddit",
        )
        assert rel.relationship_type == "same_exact_username"
        assert rel.from_evidence_id == "ev_001"

    def test_forbidden_identity_relationship_raises_value_error(self) -> None:
        graph = CorrelationGraph(case_id=200)
        for forbidden in ["same_person", "confirmed_identity", "same_owner", "same_home_address"]:
            with pytest.raises(ValueError, match="strictly forbidden"):
                graph.add_relationship(
                    from_evidence_id="ev_001",
                    to_evidence_id="ev_002",
                    relationship_type=forbidden,
                    reason="Claiming identity match",
                )

    def test_mermaid_export(self) -> None:
        graph = CorrelationGraph(case_id=200)
        graph.add_relationship(
            from_evidence_id="ev_001_abc",
            to_evidence_id="ev_002_xyz",
            relationship_type="same_exact_username",
            reason="Exact username match",
        )
        mermaid_str = graph.export_mermaid()
        assert "graph TD" in mermaid_str
        assert "same exact username" in mermaid_str

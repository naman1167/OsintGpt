"""Safety tests for correlation graph — forbidden identity relationships cannot be created."""

import pytest

from app.core.correlation_graph import _FORBIDDEN_RELATIONSHIPS, CorrelationGraph


class TestGraphIdentityClaimsSafety:
    def test_forbidden_identity_types_raise_exception(self) -> None:
        graph = CorrelationGraph(case_id=400)

        for rel_type in _FORBIDDEN_RELATIONSHIPS:
            with pytest.raises(ValueError, match="strictly forbidden"):
                graph.add_relationship(
                    from_evidence_id="ev_001",
                    to_evidence_id="ev_002",
                    relationship_type=rel_type,
                    reason="Attempting auto identity link",
                )

    def test_empty_reason_raises_value_error(self) -> None:
        graph = CorrelationGraph(case_id=400)
        with pytest.raises(ValueError, match="reason is required"):
            graph.add_relationship(
                from_evidence_id="ev_001",
                to_evidence_id="ev_002",
                relationship_type="same_exact_username",
                reason="  ",
            )

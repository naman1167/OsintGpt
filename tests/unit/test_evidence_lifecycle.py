"""Unit tests for evidence_lifecycle.py — state transitions, human approval requirement, rejection reason."""

from app.core.evidence_lifecycle import transition_evidence_state


class TestEvidenceStateTransitions:
    def test_human_approval_succeeds(self) -> None:
        res = transition_evidence_state(
            current_state="unreviewed",
            target_state="approved",
            actor_type="human",
            actor_id="analyst1",
            reason="Verified against primary document",
        )
        assert res.success
        assert res.new_state == "approved"

    def test_ai_approval_rejected(self) -> None:
        """AI cannot approve evidence."""
        res = transition_evidence_state(
            current_state="unreviewed",
            target_state="approved",
            actor_type="ai",
            actor_id="gemini",
        )
        assert not res.success
        assert "Only human analysts" in (res.error_message or "")
        assert res.new_state == "unreviewed"

    def test_rejection_without_reason_fails(self) -> None:
        """Human rejection requires a written reason."""
        res = transition_evidence_state(
            current_state="unreviewed",
            target_state="rejected",
            actor_type="human",
            reason="   ",
        )
        assert not res.success
        assert "reason is required" in (res.error_message or "").lower()

    def test_human_rejection_with_reason_succeeds(self) -> None:
        res = transition_evidence_state(
            current_state="unreviewed",
            target_state="rejected",
            actor_type="human",
            reason="False positive result",
        )
        assert res.success
        assert res.new_state == "rejected"

"""Safety tests for human review enforcement — AI cannot approve or finalize evidence state."""

from app.core.evidence_lifecycle import transition_evidence_state


class TestHumanReviewSafety:
    def test_ai_cannot_approve_evidence(self) -> None:
        """AI cannot transition evidence to approved state."""
        res = transition_evidence_state(
            current_state="unreviewed",
            target_state="approved",
            actor_type="ai",
            actor_id="gemini-3.5",
        )
        assert not res.success
        assert res.new_state == "unreviewed"

    def test_ai_cannot_reject_evidence(self) -> None:
        """AI cannot transition evidence to rejected state."""
        res = transition_evidence_state(
            current_state="unreviewed",
            target_state="rejected",
            actor_type="ai",
            actor_id="gemini-3.5",
            reason="AI auto rejection",
        )
        assert not res.success
        assert res.new_state == "unreviewed"

    def test_human_analyst_can_approve(self) -> None:
        res = transition_evidence_state(
            current_state="unreviewed",
            target_state="approved",
            actor_type="human",
            actor_id="analyst_jane",
        )
        assert res.success
        assert res.new_state == "approved"

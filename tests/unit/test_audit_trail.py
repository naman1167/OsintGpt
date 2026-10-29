"""Unit tests for audit_trail.py — immutable logging and filtering."""

from app.core.audit_trail import AuditTrailLedger


class TestAuditTrailLedger:
    def test_record_event_appends_log(self) -> None:
        ledger = AuditTrailLedger(case_id=1)
        rec = ledger.record_event(
            actor_type="human",
            actor_id="analyst_bob",
            action="approve_evidence",
            entity_type="evidence",
            entity_id="ev_123",
            old_status="unreviewed",
            new_status="approved",
            reason="Verified profile link",
        )

        assert rec.entry_id is not None
        assert rec.case_id == 1
        assert rec.action == "approve_evidence"

        recs = ledger.get_records(entity_type="evidence", entity_id="ev_123")
        assert len(recs) == 1
        assert recs[0].new_status == "approved"

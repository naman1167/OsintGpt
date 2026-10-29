"""Safety tests for claim ledger — unsupported factual claims are reclassified or flagged."""

from app.core.claim_ledger import ClaimLedger


class TestUnsupportedClaimsSafety:
    def test_unsupported_fact_reclassified(self) -> None:
        ledger = ClaimLedger(case_id=300)
        c = ledger.add_claim("The suspect lives in London", "fact", evidence_ids=[])
        assert c.claim_type == "analysis"

    def test_validate_report_claims_flags_unbacked_facts(self) -> None:
        ledger = ClaimLedger(case_id=300)
        c = ledger.add_claim("The suspect registered the domain", "fact", evidence_ids=["ev_1"])
        c.evidence_ids.clear()

        valid, violations = ledger.validate_report_claims()
        assert not valid
        assert len(violations) > 0

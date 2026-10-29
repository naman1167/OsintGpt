"""Unit tests for claim_ledger.py — fact reclassification and evidence linkage."""

from app.core.claim_ledger import ClaimLedger


class TestClaimLedger:
    def test_fact_claim_without_evidence_reclassified_to_analysis(self) -> None:
        ledger = ClaimLedger(case_id=101)
        claim = ledger.add_claim(
            text="The subject created the account in 2021",
            claim_type="fact",
            evidence_ids=[],  # No evidence provided
        )
        assert claim.claim_type == "analysis", (
            "Factual claims without evidence MUST be reclassified to analysis."
        )

    def test_fact_claim_with_evidence_retains_fact_type(self) -> None:
        ledger = ClaimLedger(case_id=101)
        claim = ledger.add_claim(
            text="Domain registration date is 2021-05-10",
            claim_type="fact",
            evidence_ids=["ev_rdap_001"],
        )
        assert claim.claim_type == "fact"

    def test_validate_report_claims_flags_unsupported_facts(self) -> None:
        ledger = ClaimLedger(case_id=101)
        c = ledger.add_claim("User registered domain", "fact", evidence_ids=["ev_1"])
        c.evidence_ids = []  # Manually cleared for test

        is_valid, violations = ledger.validate_report_claims()
        assert not is_valid
        assert len(violations) == 1

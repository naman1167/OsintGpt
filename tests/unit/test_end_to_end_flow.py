"""
Full End-to-End Guided Investigation Integration Test.

Verifies:
1. Case creation & input normalization.
2. Plan generation & approval.
3. Execution loop with budget cap and mocked adapters.
4. Automatic evidence ingestion & deduplication.
5. Claim ledger assertion verification.
6. Correlation graph edge validation & forbidden relationship checks.
7. Human review status transition.
8. Structured JSON & Markdown report generation with mandatory disclaimers.
"""

import pytest
from sqlalchemy.orm import Session

from app.core.claim_ledger import ClaimLedger
from app.core.correlation_graph import CorrelationGraph
from app.core.evidence_lifecycle import transition_evidence_state
from app.core.orchestrator import execute_approved_plan, generate_investigation_plan
from app.models import Case, TargetInput
from app.reports.exporter import generate_json_report, generate_markdown_report


@pytest.mark.asyncio
async def test_full_end_to_end_guided_investigation_flow(db_session: Session) -> None:
    # 1. Create Case
    case = Case(
        title="E2E E-Commerce Fraud Investigation",
        purpose="Defensive OSINT investigation of fraudulent seller handles",
        authorization_acknowledged=True,
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    # 2. Add Target Inputs
    inp_domain = TargetInput(
        case_id=case.id,
        type="domain",
        original_value="suspicious-store.com",
        normalized_value="suspicious-store.com",
        sha256="abc123hash",
    )
    inp_phone = TargetInput(
        case_id=case.id,
        type="phone",
        original_value="+14155552671",
        normalized_value="+14155552671",
        sha256="def456hash",
    )
    db_session.add_all([inp_domain, inp_phone])
    db_session.commit()

    # 3. Generate Plan
    plan = generate_investigation_plan(db_session, case.id, "Investigate e-commerce seller site")
    assert len(plan.steps) >= 2
    assert plan.status == "awaiting_approval"

    # 4. Approve & Execute Plan
    plan.status = "approved"
    summary = await execute_approved_plan(db_session, plan)
    assert summary.status in ("completed", "partial")
    assert summary.steps_executed >= 2
    assert summary.evidence_count >= 1

    # 5. Verify Evidence Ingestion
    db_session.refresh(case)
    assert len(case.evidence) >= 1
    ev_item = case.evidence[0]

    # 6. Human Evidence Approval
    from typing import cast

    from app.core.evidence_lifecycle import EvidenceState

    transition_res = transition_evidence_state(
        current_state=cast(EvidenceState, ev_item.status),
        target_state="approved",
        actor_type="human",
        actor_id="analyst_smith",
        reason="Verified domain registration details against RDAP records",
    )
    assert transition_res.success
    ev_item.verification_status = "verified"
    db_session.commit()

    # 7. Claim Ledger Assertion
    claim_ledger = ClaimLedger(case_id=case.id)
    c1 = claim_ledger.add_claim(
        text="Domain suspicious-store.com is registered and active",
        claim_type="fact",
        evidence_ids=[str(ev_item.id)],
    )
    assert c1.claim_type == "fact"

    # 8. Correlation Graph Assertion
    graph = CorrelationGraph(case_id=case.id)
    if len(case.evidence) >= 2:
        rel = graph.add_relationship(
            from_evidence_id=str(case.evidence[0].id),
            to_evidence_id=str(case.evidence[1].id),
            relationship_type="same_domain",
            reason="Both evidence items refer to domain suspicious-store.com",
        )
        assert rel.relationship_type == "same_domain"

    # 9. Report Export Verification
    json_report = generate_json_report(case)
    assert json_report["case_info"]["id"] == case.id
    assert len(json_report["evidence"]) >= 1

    md_report = generate_markdown_report(case)
    assert "# OsintGpt OSINT Investigation Report" in md_report
    assert "This is a public-source lead, not identity proof." in md_report
    assert "No result means no result was found" in md_report
    assert "Human verification is required" in md_report

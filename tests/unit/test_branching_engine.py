import pytest
from sqlalchemy.orm import Session

from app.core.branching_engine import (
    build_investigation_state,
    calculate_branch_priority,
    execute_investigation_branch,
    plan_and_validate_branches,
)
from app.models import Case, Evidence, TargetInput
from app.schemas import BranchProposal


def test_calculate_branch_priority():
    prop_high = BranchProposal(
        action="dns_domain",
        input_value="example.com",
        input_type="domain",
        trigger_evidence_ids=[1, 2],
        reason="Observed in evidence 1 and 2",
        objective="Domain infrastructure",
        expected_value="high",
        risk="low",
    )
    score_high = calculate_branch_priority(prop_high, current_depth=1)
    assert score_high >= 0.7

    prop_low = BranchProposal(
        action="dns_domain",
        input_value="example.com",
        input_type="domain",
        trigger_evidence_ids=[1],
        reason="Observed in evidence 1",
        objective="Domain infrastructure",
        expected_value="low",
        risk="high",
    )
    score_low = calculate_branch_priority(prop_low, current_depth=3)
    assert score_low < score_high


def test_build_investigation_state(db_session: Session):
    case = Case(
        title="State Test Case",
        purpose="Testing state building",
        authorization_acknowledged=True,
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    inp = TargetInput(
        case_id=case.id,
        type="domain",
        original_value="example.com",
        normalized_value="example.com",
        sha256="abc123hash",
    )
    db_session.add(inp)

    ev = Evidence(
        case_id=case.id,
        source_domain="example.com",
        source_type="domain",
        raw_value="example.com",
        normalized_value="example.com",
        content_hash="content123",
        status="unverified_lead",
    )
    db_session.add(ev)
    db_session.commit()

    state = build_investigation_state(db_session, case.id)
    assert state.case_id == case.id
    assert len(state.root_inputs) == 1
    assert "example.com" in state.observed_entities


@pytest.mark.asyncio
async def test_plan_and_execute_branch_flow(db_session: Session):
    case = Case(
        title="Branch Flow Test",
        purpose="Test planning and execution",
        authorization_acknowledged=True,
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    ev = Evidence(
        case_id=case.id,
        source_domain="example.com",
        source_type="domain",
        raw_value="example.com",
        normalized_value="example.com",
        content_hash="hash_domain_1",
        status="unverified_lead",
    )
    db_session.add(ev)
    db_session.commit()

    # Plan candidate branches
    branches = await plan_and_validate_branches(db_session, case.id)
    assert len(branches) > 0

    branch = branches[0]
    assert branch.status == "validated"
    assert branch.entity_value == "example.com"

    # Execute approved branch
    res = await execute_investigation_branch(db_session, branch.branch_id, user_confirmed=True)
    assert res["status"] in ("success", "completed", "partial")
    assert branch.status == "completed"

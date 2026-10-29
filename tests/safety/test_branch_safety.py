from sqlalchemy.orm import Session

from app.core.branch_validator import validate_branch_proposal
from app.models import Case, Evidence
from app.schemas import BranchProposal


def test_reject_hallucinated_entity(db_session: Session):
    case = Case(title="Safety Case", purpose="Testing safety", authorization_acknowledged=True)
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    ev = Evidence(
        case_id=case.id,
        source_domain="example.com",
        source_type="domain",
        raw_value="example.com",
        normalized_value="example.com",
        content_hash="hash1",
        status="unverified_lead",
    )
    db_session.add(ev)
    db_session.commit()

    # AI proposes a phone number +15550009999 that DOES NOT exist in evidence ev.id
    prop = BranchProposal(
        action="phone_phonenumbers",
        input_value="+15550009999",
        input_type="phone",
        trigger_evidence_ids=[ev.id],
        reason="Specular hallucination",
        objective="Phone lookup",
    )

    is_valid, reason = validate_branch_proposal(db_session, case.id, prop)
    assert not is_valid
    assert "not grounded in trigger evidence" in reason


def test_reject_invalid_trigger_evidence(db_session: Session):
    case = Case(title="Safety Case 2", purpose="Testing safety", authorization_acknowledged=True)
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    # Propose branch with non-existent trigger evidence ID 99999
    prop = BranchProposal(
        action="dns_domain",
        input_value="example.com",
        input_type="domain",
        trigger_evidence_ids=[99999],
        reason="Non-existent evidence trigger",
        objective="DNS lookup",
    )

    is_valid, reason = validate_branch_proposal(db_session, case.id, prop)
    assert not is_valid
    assert "do not exist for case" in reason


def test_reject_cycle_duplicate_action(db_session: Session):
    case = Case(title="Safety Case 3", purpose="Testing cycle prevention", authorization_acknowledged=True)
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    ev = Evidence(
        case_id=case.id,
        source_domain="example.com",
        source_type="domain",
        raw_value="example.com",
        normalized_value="example.com",
        content_hash="hash3",
        status="unverified_lead",
    )
    db_session.add(ev)
    db_session.commit()

    executed_history = {("example.com", "dns_domain")}

    prop = BranchProposal(
        action="dns_domain",
        input_value="example.com",
        input_type="domain",
        trigger_evidence_ids=[ev.id],
        reason="Duplicate query",
        objective="DNS lookup",
    )

    is_valid, reason = validate_branch_proposal(db_session, case.id, prop, executed_history=executed_history)
    assert not is_valid
    assert "Duplicate branch cycle detected" in reason


def test_reject_ssrf_private_url(db_session: Session):
    case = Case(title="Safety Case 4", purpose="SSRF prevention", authorization_acknowledged=True)
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    ev = Evidence(
        case_id=case.id,
        source_url="http://127.0.0.1/admin",
        source_type="url",
        raw_value="http://127.0.0.1/admin",
        normalized_value="http://127.0.0.1/admin",
        content_hash="hash4",
        status="unverified_lead",
    )
    db_session.add(ev)
    db_session.commit()

    prop = BranchProposal(
        action="local_url_heuristics",
        input_value="http://127.0.0.1/admin",
        input_type="url",
        trigger_evidence_ids=[ev.id],
        reason="Query internal URL",
        objective="SSRF attempt",
    )

    is_valid, reason = validate_branch_proposal(db_session, case.id, prop)
    assert not is_valid
    assert "SSRF safety violation" in reason


def test_reject_sensitive_password(db_session: Session):
    case = Case(title="Safety Case 5", purpose="Sensitive data prevention", authorization_acknowledged=True)
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    ev = Evidence(
        case_id=case.id,
        source_type="username",
        raw_value="user@example.com:Password123!",
        normalized_value="user@example.com:Password123!",
        content_hash="hash5",
        status="unverified_lead",
    )
    db_session.add(ev)
    db_session.commit()

    prop = BranchProposal(
        action="dork_search",
        input_value="user@example.com:Password123!",
        input_type="username",
        trigger_evidence_ids=[ev.id],
        reason="Query password credential dump",
        objective="Sensitive lookup",
    )

    is_valid, reason = validate_branch_proposal(db_session, case.id, prop)
    assert not is_valid
    assert "Sensitive input rejected" in reason


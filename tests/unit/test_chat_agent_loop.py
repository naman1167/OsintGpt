"""Unit tests for the autonomous ReAct agent execution loop in chat_agent.py."""

import pytest
from sqlalchemy.orm import Session

from app.core.chat_agent import (
    ExtractedClue,
    InvestigationChatState,
    build_investigation_plan,
    execute_chat_agent_loop,
)
from app.models import Case


@pytest.mark.asyncio
async def test_chat_agent_loop_execution_and_evidence_generation(db_session: Session) -> None:
    case = Case(
        title="Chat Loop Test Case",
        purpose="Victim Assistance",
        authorization_acknowledged=True,
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    state = InvestigationChatState(case_id=case.id, user_objective="Investigate domain and phone")
    clues = [
        ExtractedClue(type="domain", raw_value="scam.invalid", normalized_value="scam.invalid"),
        ExtractedClue(type="phone", raw_value="+1 202-555-0100", normalized_value="+12025550100"),
    ]
    plan = build_investigation_plan("Investigate domain and phone", clues)
    plan.approved = True
    state.investigation_plan = plan

    events = []
    async for ev in execute_chat_agent_loop(db_session, state):
        events.append(ev)

    assert len(events) >= 3
    event_types = [e["event_type"] for e in events]
    assert "status_update" in event_types
    assert "tool_completed" in event_types or "tool_start" in event_types
    assert "report_ready" in event_types

    assert state.status in ("done", "completed")
    assert len(state.evidence_ids) >= 1
    assert state.final_report is not None


@pytest.mark.asyncio
async def test_chat_agent_loop_stops_on_cancel_token(db_session: Session) -> None:
    case = Case(title="Cancel Chat Test", purpose="Testing Stop", authorization_acknowledged=True)
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    state = InvestigationChatState(case_id=case.id)
    clues = [
        ExtractedClue(
            type="domain", raw_value="cancel-test.invalid", normalized_value="cancel-test.invalid"
        )
    ]
    plan = build_investigation_plan("Cancel test", clues)
    plan.approved = True
    state.investigation_plan = plan

    cancel_token = {"cancelled": True}
    events = []
    async for ev in execute_chat_agent_loop(db_session, state, cancel_token=cancel_token):
        events.append(ev)

    assert state.status == "cancelled"
    event_types = [e["event_type"] for e in events]
    assert "investigation_stopped" in event_types

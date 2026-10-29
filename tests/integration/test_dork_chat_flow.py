"""
Integration test for full end-to-end dork query chaining in conversational chat agent.
"""

import pytest
from sqlalchemy.orm import Session

from app.config import settings
from app.core.chat_agent import (
    ExtractedClue,
    InvestigationChatState,
    build_investigation_plan,
    execute_chat_agent_loop,
)
from app.models import Case


@pytest.mark.asyncio
async def test_full_dork_investigation_chat_flow(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Use mock search provider
    monkeypatch.setattr(settings, "SEARCH_PROVIDER", "mock")

    # 1. Create backing case
    case = Case(
        title="Dork Investigation Test Case",
        purpose="Victim Assistance",
        authorization_acknowledged=True,
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    state = InvestigationChatState(case_id=case.id, user_objective="Investigate suspected seller")

    # 2. Clues extracted from natural language
    clues = [
        ExtractedClue(type="username", raw_value="fraud_seller", normalized_value="fraud_seller"),
        ExtractedClue(type="domain", raw_value="scam-deals.com", normalized_value="scam-deals.com"),
    ]

    # 3. Dynamic Plan Generated
    plan = build_investigation_plan(state.user_objective, clues)
    assert len(plan.steps) >= 2

    tool_names = [s.tool_name for s in plan.steps]
    assert "dork_search" in tool_names

    # 4. Approve Plan
    plan.approved = True
    state.investigation_plan = plan

    # 5. Execute Agent Loop
    events = []
    async for ev in execute_chat_agent_loop(db_session, state):
        events.append(ev)

    assert len(events) >= 3
    event_types = [e["event_type"] for e in events]
    assert "tool_start" in event_types or "status_update" in event_types
    assert "report_ready" in event_types

    assert state.status in ("done", "completed")
    assert len(state.evidence_ids) >= 1
    assert state.final_report is not None
    assert "This is a public-source lead, not identity proof." in state.final_report

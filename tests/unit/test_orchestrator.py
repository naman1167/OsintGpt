"""Unit tests for orchestrator.py — budget caps, cancel tokens, tool validation, and registry checks."""

import pytest
from sqlalchemy.orm import Session

from app.core.gemini_tools import validate_gemini_tool_call
from app.core.orchestrator import (
    InvestigationPlan,
    PlanStep,
    execute_approved_plan,
)
from app.models import Case


class TestGeminiToolValidation:
    def test_registered_executable_tool_returns_true(self) -> None:
        assert validate_gemini_tool_call("phone_phonenumbers")
        assert validate_gemini_tool_call("dns_domain")

    def test_blocked_or_unregistered_tool_returns_false(self) -> None:
        assert not validate_gemini_tool_call("dehashed")
        assert not validate_gemini_tool_call("intelx")
        assert not validate_gemini_tool_call("nonexistent_tool")


class TestOrchestratorBudgetAndCancel:
    @pytest.mark.asyncio
    async def test_budget_exhaustion_stops_execution(self, db_session: Session) -> None:
        case = Case(
            title="Budget Test Case", purpose="Testing budget cap", authorization_acknowledged=True
        )
        db_session.add(case)
        db_session.commit()
        db_session.refresh(case)

        # Plan with 5 steps, but max_budget=2
        plan = InvestigationPlan(
            case_id=case.id,
            objective="Budget enforcement test",
            steps=[
                PlanStep(
                    step_id=i,
                    tool_name="local_url_heuristics",
                    input_type="domain",
                    input_value=f"example{i}.com",
                    rationale="test",
                )
                for i in range(1, 6)
            ],
            estimated_queries=5,
            max_budget=2,
            status="approved",
        )

        summary = await execute_approved_plan(db_session, plan)
        assert summary.status == "budget_exceeded"
        assert summary.steps_executed == 2
        assert "Query budget of 2 reached." in summary.errors

    @pytest.mark.asyncio
    async def test_cancel_token_halts_execution_mid_run(self, db_session: Session) -> None:
        case = Case(
            title="Cancel Test Case",
            purpose="Testing cancel token",
            authorization_acknowledged=True,
        )
        db_session.add(case)
        db_session.commit()
        db_session.refresh(case)

        plan = InvestigationPlan(
            case_id=case.id,
            objective="Cancel token test",
            steps=[
                PlanStep(
                    step_id=1,
                    tool_name="local_url_heuristics",
                    input_type="domain",
                    input_value="test1.com",
                    rationale="test1",
                ),
                PlanStep(
                    step_id=2,
                    tool_name="local_url_heuristics",
                    input_type="domain",
                    input_value="test2.com",
                    rationale="test2",
                ),
            ],
            estimated_queries=2,
            max_budget=10,
            status="approved",
        )

        cancel_token = {"cancelled": True}
        summary = await execute_approved_plan(db_session, plan, cancel_token=cancel_token)
        assert summary.status == "cancelled"
        assert summary.steps_executed == 0

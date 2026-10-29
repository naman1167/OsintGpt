"""
Guided Investigation Orchestrator Engine.

Manages guided investigation planning, plan approval, budget enforcement, cancel/stop tokens,
and automatic evidence ingestion.

RULES & BOUNDARIES:
- Gemini 3.5 proposes tools from registry; execution requires explicit plan approval.
- Enforces MAX_QUERIES_PER_RUN budget cap.
- Supports cancel/stop token checking mid-investigation.
- Only registered and enabled adapters are executed.
- Automatically ingests tool outputs into Evidence via evidence_ingest module.
"""

import datetime

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.core.audit_trail import AuditTrailLedger
from app.core.evidence_ingest import ingest_tool_output_to_evidence
from app.core.gemini_tools import get_enabled_tool_declarations, validate_gemini_tool_call
from app.models import Case, ToolRun
from app.tools.osint_base import OSINTToolInput
from app.tools.registry import get_osint_tool_provider


class PlanStep(BaseModel):
    """Single step in an investigation plan."""

    step_id: int
    tool_name: str
    input_type: str
    input_value: str
    rationale: str
    user_confirmed: bool = False
    authorization_scope: str | None = None


class InvestigationPlan(BaseModel):
    """Investigation plan proposal awaiting user approval."""

    case_id: int
    objective: str
    steps: list[PlanStep]
    estimated_queries: int
    max_budget: int
    status: str = "awaiting_approval"  # awaiting_approval, approved, rejected, completed


class ExecutionSummary(BaseModel):
    """Summary of investigation execution run."""

    case_id: int
    total_steps_planned: int
    steps_executed: int
    evidence_count: int
    status: str  # completed, budget_exceeded, cancelled, partial, error
    executed_tool_names: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


def generate_investigation_plan(
    db: Session, case_id: int, user_objective: str
) -> InvestigationPlan:
    """
    Generates a proposed investigation plan based on case target inputs and enabled tool declarations.
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise ValueError(f"Case ID {case_id} not found.")

    enabled_tools = get_enabled_tool_declarations()
    tool_map = {t["name"]: t for t in enabled_tools}

    steps: list[PlanStep] = []
    step_id = 1

    # Map case inputs to appropriate tools
    for inp in case.inputs:
        in_type = inp.type
        in_val = inp.normalized_value

        if in_type == "username" and "sherlock" in tool_map:
            steps.append(
                PlanStep(
                    step_id=step_id,
                    tool_name="sherlock",
                    input_type=in_type,
                    input_value=in_val,
                    rationale=f"Search public social profile presence for username '{in_val}'",
                    user_confirmed=True,
                )
            )
            step_id += 1
        elif in_type in ("domain", "url") and "local_url_heuristics" in tool_map:
            steps.append(
                PlanStep(
                    step_id=step_id,
                    tool_name="local_url_heuristics",
                    input_type=in_type,
                    input_value=in_val,
                    rationale=f"Analyze local URL structure, Punycode, and lookalikes for '{in_val}'",
                )
            )
            step_id += 1
            if "dns_domain" in tool_map:
                steps.append(
                    PlanStep(
                        step_id=step_id,
                        tool_name="dns_domain",
                        input_type=in_type,
                        input_value=in_val,
                        rationale=f"Resolve DNS records and MX/SPF infrastructure for '{in_val}'",
                    )
                )
                step_id += 1
        elif in_type == "phone" and "phone_phonenumbers" in tool_map:
            steps.append(
                PlanStep(
                    step_id=step_id,
                    tool_name="phone_phonenumbers",
                    input_type=in_type,
                    input_value=in_val,
                    rationale=f"Parse E.164, region, and line type locally for phone '{in_val}'",
                )
            )
            step_id += 1
            if "phoneinfoga" in tool_map and tool_map["phoneinfoga"].get("status") == "configured":
                steps.append(
                    PlanStep(
                        step_id=step_id,
                        tool_name="phoneinfoga",
                        input_type=in_type,
                        input_value=in_val,
                        rationale=f"Scan telecom carrier and public search mentions for phone '{in_val}'",
                        user_confirmed=True,
                    )
                )
                step_id += 1
        elif in_type == "email" and "hibp_notification" in tool_map:
            steps.append(
                PlanStep(
                    step_id=step_id,
                    tool_name="hibp_notification",
                    input_type=in_type,
                    input_value=in_val,
                    rationale=f"Check HIBP public breach exposure index for email '{in_val}'",
                    user_confirmed=True,
                    authorization_scope="authorized_incident_response",
                )
            )
            step_id += 1

    max_budget = getattr(settings, "MAX_QUERIES_PER_RUN", 10)
    return InvestigationPlan(
        case_id=case_id,
        objective=user_objective,
        steps=steps,
        estimated_queries=len(steps),
        max_budget=max_budget,
        status="awaiting_approval",
    )


async def execute_approved_plan(
    db: Session,
    plan: InvestigationPlan,
    cancel_token: dict[str, bool] | None = None,
) -> ExecutionSummary:
    """
    Executes approved investigation plan steps with budget cap enforcement and cancel checking.
    """
    case_id = plan.case_id
    max_budget = plan.max_budget
    audit = AuditTrailLedger(case_id=case_id)

    executed_tools: list[str] = []
    errors: list[str] = []
    total_evidence_created = 0
    query_count = 0

    for step in plan.steps:
        # Check cancel token before every step
        if cancel_token and cancel_token.get("cancelled", False):
            audit.record_event(
                actor_type="system",
                actor_id="orchestrator",
                action="investigation_cancelled",
                entity_type="case",
                entity_id=str(case_id),
                reason="User triggered cancellation signal.",
            )
            return ExecutionSummary(
                case_id=case_id,
                total_steps_planned=len(plan.steps),
                steps_executed=len(executed_tools),
                evidence_count=total_evidence_created,
                status="cancelled",
                executed_tool_names=executed_tools,
                errors=errors,
            )

        # Budget cap enforcement
        if query_count >= max_budget:
            audit.record_event(
                actor_type="system",
                actor_id="orchestrator",
                action="budget_exceeded",
                entity_type="case",
                entity_id=str(case_id),
                reason=f"Exceeded maximum query budget of {max_budget}.",
            )
            return ExecutionSummary(
                case_id=case_id,
                total_steps_planned=len(plan.steps),
                steps_executed=len(executed_tools),
                evidence_count=total_evidence_created,
                status="budget_exceeded",
                executed_tool_names=executed_tools,
                errors=[*errors, f"Query budget of {max_budget} reached."],
            )

        # Validate requested tool is registered & enabled
        if not validate_gemini_tool_call(step.tool_name):
            errors.append(f"Tool '{step.tool_name}' is not registered, enabled, or executable.")
            continue

        provider = get_osint_tool_provider(step.tool_name)
        if not provider:
            errors.append(f"Provider for '{step.tool_name}' not found.")
            continue

        # Create ToolRun record
        tool_run = ToolRun(
            case_id=case_id,
            tool_name=provider.metadata.name,
            tool_version="1.0.0",
            status="running",
            started_at=datetime.datetime.now(datetime.UTC),
        )
        db.add(tool_run)
        db.commit()
        db.refresh(tool_run)

        # Execute provider adapter
        t_input = OSINTToolInput(
            input_type=step.input_type,
            value=step.input_value,
            user_confirmed=step.user_confirmed,
            authorization_scope=step.authorization_scope,
        )

        try:
            t_output = await provider.execute(t_input)
            tool_run.status = t_output.status
            tool_run.query_count = len(t_output.evidence_items)
            tool_run.finished_at = datetime.datetime.now(datetime.UTC)
            db.commit()

            # Automatic evidence ingestion
            new_evs = ingest_tool_output_to_evidence(db, case_id, tool_run, t_output)
            total_evidence_created += len(new_evs)
            executed_tools.append(step.tool_name)
            query_count += 1

            audit.record_event(
                actor_type="system",
                actor_id="orchestrator",
                action="tool_executed",
                entity_type="tool_run",
                entity_id=str(tool_run.id),
                new_status=t_output.status,
                reason=step.rationale,
            )

        except Exception as e:
            tool_run.status = "error"
            tool_run.error_code = str(e)
            tool_run.finished_at = datetime.datetime.now(datetime.UTC)
            db.commit()
            errors.append(f"Execution error on '{step.tool_name}': {e!s}")

    # Trigger Safe Autonomous Branch Planning if enabled
    if getattr(settings, "ENABLE_INVESTIGATION_BRANCHING", True):
        try:
            from app.core.branching_engine import plan_and_validate_branches
            await plan_and_validate_branches(db, case_id)
        except Exception as b_err:

            audit.record_event(
                actor_type="system",
                actor_id="orchestrator",
                action="branch_planning_failed",
                entity_type="case",
                entity_id=str(case_id),
                reason=f"Branch planning error: {b_err}",
            )

    final_status = "completed" if not errors else "partial"
    return ExecutionSummary(
        case_id=case_id,
        total_steps_planned=len(plan.steps),
        steps_executed=len(executed_tools),
        evidence_count=total_evidence_created,
        status=final_status,
        executed_tool_names=executed_tools,
        errors=errors,
    )


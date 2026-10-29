"""
Investigation Branching & Adaptive Engine.

Manages investigation state representations, branch prioritization,
marginal information gain evaluation, and branch lifecycle persistence.

STRICT CONTRACT: LLM proposes candidate branches -> Code validates -> Orchestrator executes.
"""

import datetime
import json
import logging
import uuid
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.core.audit_trail import AuditTrailLedger
from app.core.branch_planner import (
    BRANCH_PLANNER_SYSTEM_INSTRUCTION,
    build_branch_planner_prompt,
    parse_branch_proposals,
)
from app.core.branch_validator import validate_branch_proposal
from app.core.evidence_ingest import ingest_tool_output_to_evidence
from app.core.gemini_chat import generate_gemini_chat_response
from app.core.gemini_tools import get_enabled_tool_declarations
from app.models import Case, Evidence, InvestigationBranch, ToolRun
from app.schemas import BranchProposal
from app.tools.osint_base import OSINTToolInput
from app.tools.registry import get_osint_tool_provider

logger = logging.getLogger(__name__)


class InvestigationState(BaseModel):
    """Structured representation of current investigation state."""

    case_id: int
    root_inputs: list[dict[str, Any]] = Field(default_factory=list)
    observed_entities: list[str] = Field(default_factory=list)
    verified_observations: list[str] = Field(default_factory=list)
    derived_entities: list[str] = Field(default_factory=list)
    unverified_leads: list[str] = Field(default_factory=list)
    executed_tools: list[str] = Field(default_factory=list)
    visited_entities: set[tuple[str, str]] = Field(default_factory=set)  # (entity_value, action)
    active_branches_count: int = 0
    completed_branches_count: int = 0
    rejected_branches_count: int = 0
    max_depth_reached: int = 1
    query_budget_remaining: int = 20
    consecutive_empty_steps: int = 0
    contradiction_count: int = 0


def build_investigation_state(db: Session, case_id: int) -> InvestigationState:
    """Builds InvestigationState from current database records."""
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise ValueError(f"Case ID #{case_id} not found.")

    root_inputs = [
        {"id": inp.id, "type": inp.type, "value": inp.normalized_value}
        for inp in case.inputs
    ]

    evidences = db.query(Evidence).filter(Evidence.case_id == case_id).all()
    observed_entities = list({ev.normalized_value or ev.raw_value for ev in evidences if ev.normalized_value or ev.raw_value})
    verified_observations = [ev.normalized_value or "" for ev in evidences if ev.verification_status == "verified"]
    unverified_leads = [ev.normalized_value or "" for ev in evidences if ev.status == "unverified_lead"]

    tool_runs = db.query(ToolRun).filter(ToolRun.case_id == case_id).all()
    executed_tools = [tr.tool_name for tr in tool_runs]

    branches = db.query(InvestigationBranch).filter(InvestigationBranch.case_id == case_id).all()
    active_count = sum(1 for b in branches if b.status in ("proposed", "validated", "queued", "running"))
    completed_count = sum(1 for b in branches if b.status == "completed")
    rejected_count = sum(1 for b in branches if b.status == "rejected")
    max_depth = max([b.depth for b in branches], default=1)

    visited = {(b.entity_value.lower(), b.action.lower()) for b in branches if b.status != "rejected"}

    budget_max = getattr(settings, "MAX_TOTAL_TOOL_CALLS", 20)
    budget_remaining = max(0, budget_max - len(tool_runs))

    return InvestigationState(
        case_id=case_id,
        root_inputs=root_inputs,
        observed_entities=observed_entities,
        verified_observations=verified_observations,
        unverified_leads=unverified_leads,
        executed_tools=executed_tools,
        visited_entities=visited,
        active_branches_count=active_count,
        completed_branches_count=completed_count,
        rejected_branches_count=rejected_count,
        max_depth_reached=max_depth,
        query_budget_remaining=budget_remaining,
    )


def calculate_branch_priority(proposal: BranchProposal, current_depth: int) -> float:
    """Calculates deterministic hybrid branch priority score (0.0 to 1.0)."""
    score = 0.5

    # Value bonus
    val_map = {"low": 0.1, "medium": 0.25, "high": 0.4}
    score += val_map.get(proposal.expected_value.lower(), 0.2)

    # Risk penalty
    risk_map = {"low": 0.0, "medium": 0.1, "high": 0.25}
    score -= risk_map.get(proposal.risk.lower(), 0.0)

    # Depth penalty (deeper branches receive lower priority)
    score -= (current_depth - 1) * 0.05

    # Multi-evidence grounding bonus
    if len(proposal.trigger_evidence_ids) > 1:
        score += 0.1

    return max(0.05, min(0.99, round(score, 2)))


def load_branching_playbook() -> str:
    """Loads branching methodology playbook markdown."""
    try:
        with open("knowledge/methodologies/investigation_branching.md", encoding="utf-8") as f:
            return f.read()
    except Exception:
        return "Always ground branch proposals in existing evidence. Validate tools before executing."


async def plan_and_validate_branches(db: Session, case_id: int) -> list[InvestigationBranch]:
    """
    Main pipeline:
    1. Build state
    2. Retrieve evidence & methodology
    3. Generate LLM candidate proposals (or fallback deterministic proposals)
    4. Run deterministic BranchValidator on every proposal
    5. Prioritize and persist branch records in DB
    """
    audit = AuditTrailLedger(case_id=case_id)
    state = build_investigation_state(db, case_id)

    # Check budget and max active branches
    if state.query_budget_remaining <= 0:
        logger.info(f"Case #{case_id} reached total query budget limit.")
        return []

    max_active = getattr(settings, "MAX_ACTIVE_BRANCHES", 5)
    if state.active_branches_count >= max_active:
        logger.info(f"Case #{case_id} reached active branch limit ({max_active}).")
        return []

    recent_evidences = (
        db.query(Evidence)
        .filter(Evidence.case_id == case_id)
        .order_by(Evidence.retrieved_at.desc())
        .limit(10)
        .all()
    )

    if not recent_evidences:
        return []

    enabled_tools = get_enabled_tool_declarations()
    playbook = load_branching_playbook()

    # 1. Ask LLM for branch proposals
    prompt = build_branch_planner_prompt(case_id, recent_evidences, enabled_tools, playbook)
    proposals: list[BranchProposal] = []

    try:
        combined_prompt = f"{BRANCH_PLANNER_SYSTEM_INSTRUCTION}\n\n{prompt}"
        raw_llm = await generate_gemini_chat_response(combined_prompt, purpose="orchestrator")
        proposals = parse_branch_proposals(raw_llm)
    except Exception as e:


        logger.warning(f"LLM branch generation failed: {e}. Falling back to deterministic heuristics.")

    # Fallback heuristic proposals if LLM returned none or failed
    if not proposals:
        for ev in recent_evidences[:3]:
            val = ev.normalized_value or ev.raw_value
            if not val:
                continue
            if ev.source_type == "domain" or "http" in (ev.source_url or ""):
                proposals.append(
                    BranchProposal(
                        action="dns_domain",
                        input_value=ev.source_domain or val,
                        input_type="domain",
                        trigger_evidence_ids=[ev.id],
                        reason=f"Automated DNS pivot for observed domain '{ev.source_domain or val}'",
                        objective="Identify DNS infrastructure and mail servers",
                        expected_value="medium",
                        risk="low",
                    )
                )

    created_branches: list[InvestigationBranch] = []

    for prop in proposals[: getattr(settings, "MAX_NEW_BRANCHES_PER_STEP", 3)]:
        # Determine depth from trigger evidence
        parent_depth = 1
        is_valid, rejection_reason = validate_branch_proposal(
            db=db,
            case_id=case_id,
            proposal=prop,
            current_depth=parent_depth,
            executed_history=state.visited_entities,
        )

        b_id = f"BR-{uuid.uuid4().hex[:8]}"
        priority = calculate_branch_priority(prop, current_depth=parent_depth)

        db_branch = InvestigationBranch(
            branch_id=b_id,
            case_id=case_id,
            trigger_evidence_ids=json.dumps(prop.trigger_evidence_ids),
            entity_value=prop.input_value,
            entity_type=prop.input_type,
            action=prop.action,
            objective=prop.objective,
            reason=prop.reason,
            status="validated" if is_valid else "rejected",
            depth=parent_depth,
            priority=priority,
            expected_value=prop.expected_value,
            risk=prop.risk,
            stop_condition=prop.stop_condition,
            rejection_reason=rejection_reason,
            created_at=datetime.datetime.now(datetime.UTC),
        )
        db.add(db_branch)
        db.commit()
        db.refresh(db_branch)

        audit.record_event(
            actor_type="system",
            actor_id="branching_engine",
            action="branch_created",
            entity_type="investigation_branch",
            entity_id=b_id,
            new_status=db_branch.status,
            reason=prop.reason if is_valid else rejection_reason,
        )

        if is_valid:
            created_branches.append(db_branch)
            state.visited_entities.add((prop.input_value.lower(), prop.action.lower()))

    return created_branches


async def execute_investigation_branch(
    db: Session, branch_id: str, user_confirmed: bool = True
) -> dict[str, Any]:
    """
    Executes a single validated investigation branch via the tool adapter registry.
    Integrates with existing evidence ingestion and confidence scoring.
    """
    branch = db.query(InvestigationBranch).filter(InvestigationBranch.branch_id == branch_id).first()
    if not branch:
        raise ValueError(f"Branch '{branch_id}' not found.")

    if branch.status in ("completed", "running", "rejected"):
        return {"status": branch.status, "message": f"Branch already in '{branch.status}' state."}

    audit = AuditTrailLedger(case_id=branch.case_id)
    branch.status = "running"
    branch.started_at = datetime.datetime.now(datetime.UTC)
    db.commit()

    provider = get_osint_tool_provider(branch.action)
    if not provider:
        branch.status = "failed"
        branch.rejection_reason = f"Provider adapter for '{branch.action}' unavailable."
        db.commit()
        return {"status": "failed", "error": branch.rejection_reason}

    tool_run = ToolRun(
        case_id=branch.case_id,
        tool_name=provider.metadata.name,
        tool_version="1.0.0",
        status="running",
        started_at=datetime.datetime.now(datetime.UTC),
    )
    db.add(tool_run)
    db.commit()
    db.refresh(tool_run)

    t_input = OSINTToolInput(
        input_type=branch.entity_type,
        value=branch.entity_value,
        user_confirmed=user_confirmed,
    )

    try:
        t_output = await provider.execute(t_input)
        tool_run.status = t_output.status
        tool_run.query_count = len(t_output.evidence_items)
        tool_run.finished_at = datetime.datetime.now(datetime.UTC)
        db.commit()

        new_evs = ingest_tool_output_to_evidence(db, branch.case_id, tool_run, t_output)

        branch.status = "completed" if t_output.status == "success" else t_output.status
        branch.result_evidence_ids = json.dumps([ev.id for ev in new_evs])
        branch.completed_at = datetime.datetime.now(datetime.UTC)
        db.commit()

        audit.record_event(
            actor_type="system",
            actor_id="branching_engine",
            action="branch_executed",
            entity_type="investigation_branch",
            entity_id=branch.branch_id,
            new_status=branch.status,
            reason=f"Executed branch action '{branch.action}' on '{branch.entity_value}'. Created {len(new_evs)} evidence items.",
        )

        return {
            "status": branch.status,
            "branch_id": branch.branch_id,
            "evidence_created": len(new_evs),
            "tool_run_id": tool_run.id,
        }

    except Exception as e:
        branch.status = "failed"
        branch.rejection_reason = str(e)
        tool_run.status = "error"
        tool_run.error_code = str(e)
        db.commit()
        logger.error(f"Execution failed for branch '{branch_id}': {e}")
        return {"status": "failed", "error": str(e)}


async def execute_recursive_deep_search(
    db: Session,
    case_id: int,
    initial_selector: str,
    initial_type: str = "username",
    max_depth: int = 4,
    user_confirmed: bool = True,
) -> dict[str, Any]:
    """
    Executes an automated multi-depth recursive search (inspired by osintsearch.org Depths 1 to 4).
    Automatically chains discovered handles, usernames, and email addresses into subsequent tool runs.
    """
    audit = AuditTrailLedger(case_id=case_id)
    visited_entities: set[str] = {initial_selector.lower()}
    depth_reports: list[dict[str, Any]] = []

    current_queue = [(initial_selector, initial_type, 1, None)]  # (value, type, depth, parent_id)
    total_branches_executed = 0

    while current_queue:
        selector_val, sel_type, depth_lvl, parent_b_id = current_queue.pop(0)
        if depth_lvl > max_depth:
            continue

        logger.info(f"[DeepSearch] Depth {depth_lvl}/{max_depth}: Proposing branches for {sel_type} '{selector_val}'")

        # Propose branches
        proposals = await propose_branches(db, case_id)
        matching_proposals = [p for p in proposals if p.input_value.lower() == selector_val.lower()]
        if not matching_proposals and proposals:
            matching_proposals = proposals[:2]

        created_branches = []
        for prop in matching_proposals[:2]:
            b_resp = create_branch_from_proposal(db, case_id, prop, parent_branch_id=parent_b_id)
            approve_branch(db, b_resp.branch_id)
            exec_res = await execute_branch(db, b_resp.branch_id, user_confirmed=user_confirmed)
            total_branches_executed += 1
            created_branches.append(exec_res)

        # Harvest newly discovered entities from evidence
        evs = db.query(Evidence).filter(Evidence.case_id == case_id).all()
        for ev in evs:
            candidate = (ev.normalized_value or ev.raw_value or "").strip()
            if candidate and candidate.lower() not in visited_entities and len(candidate) > 2:
                visited_entities.add(candidate.lower())
                next_type = "email" if "@" in candidate else ("phone" if candidate.replace("+", "").isdigit() else "username")
                if depth_lvl + 1 <= max_depth and len(current_queue) < 6:
                    current_queue.append((candidate, next_type, depth_lvl + 1, parent_b_id))

        depth_reports.append({
            "depth": depth_lvl,
            "selector": selector_val,
            "branches_executed": len(created_branches),
        })

    audit.record_event(
        actor_type="system",
        actor_id="recursive_deep_search",
        action="deep_search_completed",
        entity_type="case",
        entity_id=str(case_id),
        new_status="completed",
        reason=f"Completed recursive search up to depth {max_depth}. Executed {total_branches_executed} branches across {len(visited_entities)} entities.",
    )

    return {
        "case_id": case_id,
        "max_depth": max_depth,
        "total_branches_executed": total_branches_executed,
        "discovered_entities_count": len(visited_entities),
        "depth_reports": depth_reports,
    }


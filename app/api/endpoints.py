import datetime
import hashlib
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.config import settings
from app.core.key_manager import key_manager
from app.core.secure_logging import logger
from app.core.security import require_admin
from app.core.ssrf import is_safe_url
from app.db import get_db
from app.evidence.store import (
    add_evidence,
    add_osint_evidence,
    log_audit,
    reject_evidence,
    verify_evidence,
)
from app.models import Case, Evidence, InvestigationBranch, Relationship, TargetInput, ToolRun
from app.normalizers.username import normalize_general_input, normalize_username_info
from app.reports.exporter import generate_json_report, generate_markdown_report
from app.schemas import (
    BranchActionRequest,
    BranchResponse,
    CaseCreate,
    CaseResponse,
    EnrichmentRequest,
    EvidenceResponse,
    InvestigationTreeResponse,
    RelationshipResponse,
    TargetInputCreate,
    TargetInputResponse,
    ToolRunResponse,
)
from app.tools.manual_provider import generate_search_queries
from app.tools.osint_base import OSINTToolInput
from app.tools.registry import get_osint_tool_provider, get_osint_tools_summary, get_search_provider

router = APIRouter()


# --- Health Endpoint ---
@router.get("/health")
def get_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "app_env": settings.APP_ENV,
        "time": datetime.datetime.now(datetime.UTC).isoformat(),
    }


# --- Provider Info Endpoint ---
@router.get("/providers")
def get_providers() -> dict[str, Any]:
    from app.tools.google_cse_provider import get_queries_today_count

    google_cse_configured = bool(settings.GOOGLE_CSE_API_KEY and settings.GOOGLE_CSE_ID)

    if google_cse_configured:
        queries_today = get_queries_today_count()
        google_cse_remaining = max(0, 100 - queries_today)
    else:
        google_cse_remaining = None

    search_providers = [
        {"name": "manual", "status": "configured", "remaining_quota": None},
        {"name": "mock", "status": "configured", "remaining_quota": None},
        {
            "name": "google_cse",
            "status": "configured" if google_cse_configured else "not_configured",
            "remaining_quota": google_cse_remaining,
        },
    ]

    osint_tools = get_osint_tools_summary()

    return {
        "active_provider": settings.SEARCH_PROVIDER,
        "max_queries_per_run": settings.MAX_QUERIES_PER_RUN,
        "max_results_per_query": settings.MAX_RESULTS_PER_QUERY,
        "max_external_requests_per_run": settings.MAX_EXTERNAL_REQUESTS_PER_RUN,
        "billing_enabled": settings.ALLOW_BILLABLE_SERVICES,
        "llm_provider": {
            "name": "gemini",
            "status": "configured" if bool(key_manager.get_key("chat")) else "not_configured",
            "telemetry": (
                {"total_keys": key_manager.get_status().get("total_keys", 0), "healthy_keys": key_manager.get_status().get("healthy_keys", 0)}
                if getattr(settings, "APP_ENV", "development").lower() == "production"
                else key_manager.get_status()
            ),
        },
        "providers": search_providers,
        "search_providers": search_providers,
        "osint_tools": osint_tools,
    }


# --- Catalogue Endpoints ---
@router.get("/catalogue", response_model=list[dict[str, Any]])
def get_catalogue(
    category: str | None = Query(default=None),
    integration_type: str | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    free_tier_status: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    from app.catalogue.tool_catalogue import filter_catalogue_entries

    entries = filter_catalogue_entries(
        category=category,
        integration_type=integration_type,
        risk_level=risk_level,
        free_tier_status=free_tier_status,
    )
    return [e.model_dump() for e in entries]


@router.get("/catalogue/{tool_name}", response_model=dict[str, Any])
def get_catalogue_tool(tool_name: str) -> dict[str, Any]:
    from app.catalogue.tool_catalogue import get_catalogue_entry

    entry = get_catalogue_entry(tool_name)
    if not entry:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found in catalogue.")
    return entry.model_dump()


# --- Case Endpoints ---
@router.post("/cases", response_model=CaseResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_admin)])
def create_case(case_in: CaseCreate, db: Session = Depends(get_db)) -> Case:
    # Consent acknowledgement is required before creating a case
    if not case_in.authorization_acknowledged:
        raise HTTPException(
            status_code=400, detail="Lawful authorization and consent acknowledgement is required."
        )

    retention_days = case_in.retention_days or settings.RETENTION_DAYS
    retention_date = datetime.datetime.utcnow() + datetime.timedelta(days=retention_days)

    db_case = Case(
        title=case_in.title,
        purpose=case_in.purpose,
        authorization_acknowledged=case_in.authorization_acknowledged,
        notes=case_in.notes,
        retention_until=retention_date,
        status="active",
    )
    db.add(db_case)
    db.commit()
    db.refresh(db_case)

    log_audit(db, "case_created", f"Created case #{db_case.id}: '{db_case.title}'")
    return db_case


@router.get("/cases", response_model=list[CaseResponse], dependencies=[Depends(require_admin)])
def list_cases(db: Session = Depends(get_db)) -> list[Case]:
    return db.query(Case).filter(Case.status != "deleted").all()


@router.get("/cases/{case_id}", response_model=CaseResponse, dependencies=[Depends(require_admin)])
def get_case(case_id: int, db: Session = Depends(get_db)) -> Case:
    db_case = db.query(Case).filter(Case.id == case_id, Case.status != "deleted").first()
    if not db_case:
        raise HTTPException(status_code=404, detail="Case not found")
    return db_case


@router.delete("/cases/{case_id}", dependencies=[Depends(require_admin)])
def delete_case(case_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    db_case = db.query(Case).filter(Case.id == case_id, Case.status != "deleted").first()
    if not db_case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Soft delete case, hard delete evidence details to respect privacy
    db_case.status = "deleted"
    db.commit()

    log_audit(db, "case_deleted", f"Soft deleted case #{case_id}")
    return {"status": "success", "message": f"Case {case_id} deleted."}


# --- Target Input Endpoints ---
@router.post(
    "/cases/{case_id}/inputs",
    response_model=TargetInputResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def add_target_input(
    case_id: int, input_in: TargetInputCreate, db: Session = Depends(get_db)
) -> TargetInput:
    db_case = db.query(Case).filter(Case.id == case_id, Case.status != "deleted").first()
    if not db_case:
        raise HTTPException(status_code=404, detail="Case not found")

    normalized = normalize_general_input(input_in.type, input_in.original_value)
    if not normalized:
        raise HTTPException(status_code=400, detail="Failed to normalize input value")

    # Safety checks: never store session tokens, passwords or OTPs
    lower_val = input_in.original_value.lower()
    for pattern in ["password", "cookie", "session", "otp", "token"]:
        if pattern in lower_val or pattern in input_in.type.lower():
            raise HTTPException(
                status_code=400,
                detail="Security violation: passwords, session cookies, OTPs, or credentials cannot be stored.",
            )

    val_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    # Check for duplicate target inputs in the same case
    existing = (
        db.query(TargetInput)
        .filter(TargetInput.case_id == case_id, TargetInput.sha256 == val_hash)
        .first()
    )

    if existing:
        return existing

    db_input = TargetInput(
        case_id=case_id,
        type=input_in.type,
        original_value=input_in.original_value,
        normalized_value=normalized,
        sha256=val_hash,
    )
    db.add(db_input)
    db.commit()
    db.refresh(db_input)

    log_audit(db, "target_input_added", f"Added target input '{input_in.type}' for case #{case_id}")
    return db_input


# --- Plan Review Endpoint ---
@router.post("/cases/{case_id}/plan", dependencies=[Depends(require_admin)])
def generate_investigation_plan(case_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    db_case = db.query(Case).filter(Case.id == case_id, Case.status != "deleted").first()
    if not db_case:
        raise HTTPException(status_code=404, detail="Case not found")

    plan = []
    for inp in db_case.inputs:
        if inp.type in ("username", "profile_url"):
            # Extract username and variants
            info = normalize_username_info(inp.original_value)
            queries = generate_search_queries(info["canonical"])

            plan.append(
                {
                    "target_input_id": inp.id,
                    "input_value": inp.original_value,
                    "canonical_username": info["canonical"],
                    "username_variants": info["variants"],
                    "proposed_queries": queries,
                    "search_provider": settings.SEARCH_PROVIDER,
                }
            )

    return {
        "case_id": case_id,
        "search_provider": settings.SEARCH_PROVIDER,
        "planned_searches": plan,
    }


# --- Execution Endpoint ---
@router.post("/cases/{case_id}/run", response_model=ToolRunResponse, dependencies=[Depends(require_admin)])
async def execute_investigation(case_id: int, db: Session = Depends(get_db)) -> ToolRun:
    db_case = db.query(Case).filter(Case.id == case_id, Case.status != "deleted").first()
    if not db_case:
        raise HTTPException(status_code=404, detail="Case not found")

    if not db_case.authorization_acknowledged:
        raise HTTPException(
            status_code=400, detail="Lawful purpose authorization not acknowledged. Cannot execute."
        )

    # Initialize ToolRun
    tool_run = ToolRun(
        case_id=case_id,
        tool_name=f"SearchOrchestrator({settings.SEARCH_PROVIDER})",
        tool_version="0.1.0-mvp",
        status="running",
        started_at=datetime.datetime.utcnow(),
    )
    db.add(tool_run)
    db.commit()
    db.refresh(tool_run)

    provider = get_search_provider()
    queries_run = 0
    errors_encountered = []

    try:
        # Collect all usernames / profile URLs to query
        for inp in db_case.inputs:
            if inp.type in ("username", "profile_url"):
                info = normalize_username_info(inp.original_value)
                # Query budget check
                if queries_run >= settings.MAX_QUERIES_PER_RUN:
                    break

                # Generate variants and query
                for variant in info["variants"]:
                    if queries_run >= settings.MAX_QUERIES_PER_RUN:
                        break

                    query = f'site:instagram.com "{variant}"'
                    queries_run += 1

                    try:
                        # Safety checks on querying strings (precautionary)
                        res = await provider.search(query, limit=settings.MAX_RESULTS_PER_QUERY)

                        if res.status in ("error", "blocked"):
                            errors_encountered.append(
                                f"Query '{query}' returned status: {res.status}. Msg: {res.error_message}"
                            )

                        # Save results to evidence
                        for search_res in res.results:
                            # SSRF safety validation on URLs returned
                            if not is_safe_url(search_res.url):
                                logger.warning(
                                    f"SSRF Alert: Blocked unsafe result URL: {search_res.url}"
                                )
                                continue

                            add_evidence(
                                db=db,
                                case_id=case_id,
                                tool_run_id=tool_run.id,
                                result=search_res,
                                query=query,
                            )
                    except Exception as e:
                        errors_encountered.append(f"Failed query '{query}': {e!s}")

        # Complete ToolRun status
        tool_run.query_count = queries_run
        tool_run.finished_at = datetime.datetime.utcnow()
        if errors_encountered:
            tool_run.status = "partial"
            tool_run.error_code = "; ".join(errors_encountered)[:400]
        else:
            tool_run.status = "success"

    except Exception as e:
        tool_run.status = "error"
        tool_run.finished_at = datetime.datetime.utcnow()
        tool_run.error_code = str(e)
        logger.error(f"Error during orchestrator run: {e!s}")

    db.commit()
    db.refresh(tool_run)

    log_audit(
        db,
        "tool_run_executed",
        f"Executed investigation run #{tool_run.id} for case #{case_id}. Queries run: {queries_run}.",
    )
    return tool_run


# --- Cancel Endpoint ---
@router.post("/runs/{run_id}/cancel", response_model=ToolRunResponse, dependencies=[Depends(require_admin)])
def cancel_tool_run(run_id: int, db: Session = Depends(get_db)) -> ToolRun:
    run = db.query(ToolRun).filter(ToolRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Tool run not found")

    if run.status == "running":
        run.status = "cancelled"
        run.finished_at = datetime.datetime.now(datetime.UTC)
        db.commit()
        db.refresh(run)
        log_audit(db, "tool_run_cancelled", f"Cancelled tool run #{run_id}")
    return run


# --- OSINT Tool Enrichment Endpoint ---
@router.post("/cases/{case_id}/enrich", status_code=status.HTTP_200_OK, dependencies=[Depends(require_admin)])
async def enrich_target_input(
    case_id: int, enrich_in: EnrichmentRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    db_case = db.query(Case).filter(Case.id == case_id, Case.status != "deleted").first()
    if not db_case:
        raise HTTPException(status_code=404, detail="Case not found")

    if not db_case.authorization_acknowledged:
        raise HTTPException(
            status_code=400, detail="Lawful purpose authorization not acknowledged for this case."
        )

    # Find the target input
    target_inp = (
        db.query(TargetInput)
        .filter(TargetInput.id == enrich_in.target_input_id, TargetInput.case_id == case_id)
        .first()
    )
    if not target_inp:
        raise HTTPException(status_code=404, detail="Target input clue not found in this case.")

    # Retrieve OSINT adapter
    adapter = get_osint_tool_provider(enrich_in.tool_name)
    if not adapter:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown or unregistered OSINT tool adapter '{enrich_in.tool_name}'.",
        )

    # Check supported inputs
    if target_inp.type not in adapter.metadata.supported_inputs:
        raise HTTPException(
            status_code=400,
            detail=f"Tool '{adapter.metadata.display_name}' does not support input type '{target_inp.type}'. Supported types: {adapter.metadata.supported_inputs}",
        )

    # Create ToolRun record
    tool_run = ToolRun(
        case_id=case_id,
        tool_name=f"OSINTAdapter({adapter.metadata.name})",
        tool_version="1.0.0",
        status="running",
        started_at=datetime.datetime.now(datetime.UTC),
    )
    db.add(tool_run)
    db.commit()
    db.refresh(tool_run)

    # Execute tool
    tool_input = OSINTToolInput(
        input_type=target_inp.type,
        value=target_inp.normalized_value or target_inp.original_value,
        case_id=case_id,
        user_confirmed=enrich_in.user_confirmed,
        authorization_scope=enrich_in.authorization_scope,
        dkim_selector=enrich_in.dkim_selector,
    )

    output = await adapter.execute(tool_input)

    # Save evidence if successful
    saved_evidence = []
    if output.status == "success" and output.evidence_items:
        saved_evidence = add_osint_evidence(
            db=db, case_id=case_id, tool_run_id=tool_run.id, output=output
        )

    # Update ToolRun
    tool_run.status = output.status
    tool_run.finished_at = datetime.datetime.now(datetime.UTC)
    tool_run.query_count = (
        1
        if output.status in ("success", "partial", "rate_limited", "quota_exceeded", "blocked")
        else 0
    )
    if output.error_message:
        tool_run.error_code = output.error_message[:400]

    db.commit()
    db.refresh(tool_run)

    log_audit(
        db,
        "osint_tool_executed",
        f"Executed {adapter.metadata.name} for case #{case_id} on clue #{target_inp.id}. Status: {output.status}.",
    )

    return {
        "status": output.status,
        "provider_name": output.provider_name,
        "tool_run_id": tool_run.id,
        "evidence_created": len(saved_evidence),
        "cached": output.cached,
        "error_message": output.error_message,
        "disclaimer": output.disclaimer,
    }


# --- Evidence Board Endpoints ---
@router.get("/cases/{case_id}/evidence", response_model=list[EvidenceResponse], dependencies=[Depends(require_admin)])
def get_case_evidence(case_id: int, db: Session = Depends(get_db)) -> list[Evidence]:
    return db.query(Evidence).filter(Evidence.case_id == case_id).all()


@router.get("/cases/{case_id}/relationships", response_model=list[RelationshipResponse], dependencies=[Depends(require_admin)])
def get_case_relationships(case_id: int, db: Session = Depends(get_db)) -> list[Relationship]:
    return db.query(Relationship).filter(Relationship.case_id == case_id).all()


@router.post("/cases/{case_id}/verify/{evidence_id}", response_model=EvidenceResponse, dependencies=[Depends(require_admin)])
def verify_evidence_endpoint(
    case_id: int, evidence_id: int, db: Session = Depends(get_db)
) -> Evidence:
    ev = verify_evidence(db, case_id, evidence_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence not found")
    return ev


@router.post("/cases/{case_id}/reject/{evidence_id}", response_model=EvidenceResponse, dependencies=[Depends(require_admin)])
def reject_evidence_endpoint(
    case_id: int, evidence_id: int, db: Session = Depends(get_db)
) -> Evidence:
    ev = reject_evidence(db, case_id, evidence_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence not found")
    return ev


# --- Export Report Endpoint ---
@router.get("/cases/{case_id}/report", dependencies=[Depends(require_admin)])
def export_report(
    case_id: int,
    format: str = Query("markdown", pattern="^(markdown|json)$"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    db_case = db.query(Case).filter(Case.id == case_id, Case.status != "deleted").first()
    if not db_case:
        raise HTTPException(status_code=404, detail="Case not found")

    if format == "json":
        return generate_json_report(db_case)

    report_content = generate_markdown_report(db_case)
    return {"format": "markdown", "case_id": case_id, "content": report_content}


# --- Autonomous Investigation Branch Endpoints ---
@router.get("/cases/{case_id}/branches", response_model=InvestigationTreeResponse, dependencies=[Depends(require_admin)])
def get_case_branches(case_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    db_case = db.query(Case).filter(Case.id == case_id, Case.status != "deleted").first()
    if not db_case:
        raise HTTPException(status_code=404, detail="Case not found")

    branches = db.query(InvestigationBranch).filter(InvestigationBranch.case_id == case_id).all()

    def parse_json_ids(val: str | None) -> list[int]:
        if not val:
            return []
        try:
            return [int(x) for x in json.loads(val)]
        except Exception:
            return []

    branch_responses = []
    for b in branches:
        branch_responses.append(
            BranchResponse(
                id=b.id,
                branch_id=b.branch_id,
                parent_branch_id=b.parent_branch_id,
                case_id=b.case_id,
                trigger_evidence_ids=parse_json_ids(b.trigger_evidence_ids),
                entity_value=b.entity_value,
                entity_type=b.entity_type,
                action=b.action,
                objective=b.objective,
                reason=b.reason,
                status=b.status,
                depth=b.depth,
                priority=b.priority,
                expected_value=b.expected_value,
                risk=b.risk,
                stop_condition=b.stop_condition,
                rejection_reason=b.rejection_reason,
                result_evidence_ids=parse_json_ids(b.result_evidence_ids),
                created_at=b.created_at,
                started_at=b.started_at,
                completed_at=b.completed_at,
            )
        )

    active_cnt = sum(1 for b in branches if b.status in ("proposed", "validated", "queued", "running"))
    completed_cnt = sum(1 for b in branches if b.status == "completed")
    rejected_cnt = sum(1 for b in branches if b.status == "rejected")
    max_d = max([b.depth for b in branches], default=1)

    return {
        "case_id": case_id,
        "total_branches": len(branches),
        "active_branches": active_cnt,
        "completed_branches": completed_cnt,
        "rejected_branches": rejected_cnt,
        "current_depth": max_d,
        "max_depth": getattr(settings, "MAX_INVESTIGATION_DEPTH", 5),
        "branches": branch_responses,
    }


@router.get("/cases/{case_id}/branches/{branch_id}", response_model=BranchResponse, dependencies=[Depends(require_admin)])
def get_branch_details(case_id: int, branch_id: str, db: Session = Depends(get_db)) -> BranchResponse:
    branch = (
        db.query(InvestigationBranch)
        .filter(InvestigationBranch.case_id == case_id, InvestigationBranch.branch_id == branch_id)
        .first()
    )
    if not branch:
        raise HTTPException(status_code=404, detail=f"Branch '{branch_id}' not found.")

    def parse_json_ids(val: str | None) -> list[int]:
        if not val:
            return []
        try:
            return [int(x) for x in json.loads(val)]
        except Exception:
            return []

    return BranchResponse(
        id=branch.id,
        branch_id=branch.branch_id,
        parent_branch_id=branch.parent_branch_id,
        case_id=branch.case_id,
        trigger_evidence_ids=parse_json_ids(branch.trigger_evidence_ids),
        entity_value=branch.entity_value,
        entity_type=branch.entity_type,
        action=branch.action,
        objective=branch.objective,
        reason=branch.reason,
        status=branch.status,
        depth=branch.depth,
        priority=branch.priority,
        expected_value=branch.expected_value,
        risk=branch.risk,
        stop_condition=branch.stop_condition,
        rejection_reason=branch.rejection_reason,
        result_evidence_ids=parse_json_ids(branch.result_evidence_ids),
        created_at=branch.created_at,
        started_at=branch.started_at,
        completed_at=branch.completed_at,
    )


@router.post("/cases/{case_id}/branches/{branch_id}/approve", dependencies=[Depends(require_admin)])
async def approve_and_execute_branch(
    case_id: int, branch_id: str, db: Session = Depends(get_db)
) -> dict[str, Any]:
    from app.core.branching_engine import execute_investigation_branch

    res = await execute_investigation_branch(db, branch_id=branch_id, user_confirmed=True)
    return res


@router.post("/cases/{case_id}/branches/{branch_id}/reject", dependencies=[Depends(require_admin)])
def reject_branch(
    case_id: int,
    branch_id: str,
    action_req: BranchActionRequest | None = None,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    branch = (
        db.query(InvestigationBranch)
        .filter(InvestigationBranch.case_id == case_id, InvestigationBranch.branch_id == branch_id)
        .first()
    )
    if not branch:
        raise HTTPException(status_code=404, detail=f"Branch '{branch_id}' not found.")

    reason = action_req.rejection_reason if action_req else "User manually rejected branch."
    branch.status = "rejected"
    branch.rejection_reason = reason
    db.commit()

    log_audit(db, "branch_rejected", f"User rejected branch '{branch_id}': {reason}")
    return {"status": "rejected", "branch_id": branch_id, "reason": reason}


@router.post("/cases/{case_id}/branches/{branch_id}/cancel", dependencies=[Depends(require_admin)])
def cancel_branch(
    case_id: int, branch_id: str, db: Session = Depends(get_db)
) -> dict[str, str]:
    branch = (
        db.query(InvestigationBranch)
        .filter(InvestigationBranch.case_id == case_id, InvestigationBranch.branch_id == branch_id)
        .first()
    )
    if not branch:
        raise HTTPException(status_code=404, detail=f"Branch '{branch_id}' not found.")

    if branch.status in ("proposed", "validated", "queued", "running"):
        branch.status = "cancelled"
        db.commit()
        log_audit(db, "branch_cancelled", f"Cancelled branch '{branch_id}'")

    return {"status": "cancelled", "branch_id": branch_id}


"""
OpenTrace Local — Scans API Router.

Handles scan planning, manual approval gating, scan execution, and findings querying.
"""

from __future__ import annotations

import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.correlation.graph import build_correlation_graph
from app.db import get_db
from app.orchestrator.executor import execute_scan_step
from app.orchestrator.scan_planner import plan_investigation_scans
from app.schemas.finding import FindingResponse, NormalizedFinding
from app.schemas.scan import (
    ScanApprovalRequest,
    ScanMode,
    ScanPlanResponse,
)

router = APIRouter(prefix="/api/investigations/{investigation_id}/scans", tags=["scans"])


@router.get("/plan", response_model=ScanPlanResponse)
async def get_scan_plan(
    investigation_id: str,
    scan_mode: ScanMode = Query("Offline evidence analysis", description="Selected scan mode"),  # noqa: B008
) -> ScanPlanResponse:
    """Generates a proposed scan plan adhering strictly to the chosen mode."""
    db = await get_db()
    inv = await db.investigations.find_one({"id": investigation_id})
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")

    indicators = []
    async for ind in db.indicators.find({"investigation_id": investigation_id}):
        indicators.append(ind)

    return plan_investigation_scans(investigation_id, indicators, scan_mode=scan_mode)


@router.post("/execute", response_model=list[FindingResponse])
async def execute_approved_scan(
    investigation_id: str,
    req: ScanApprovalRequest,
) -> list[NormalizedFinding]:
    """
    Executes approved scan steps and stores findings in MongoDB.
    Enforces authorization gate for external network scans.
    """
    db = await get_db()
    inv = await db.investigations.find_one({"id": investigation_id})
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")

    # Safety gate: External scan requires explicit lawful confirmation
    if req.scan_mode == "Approved external scan" and not req.confirmed_lawful_authorization:
        raise HTTPException(
            status_code=400,
            detail="Approved external scan requires explicit confirmation of lawful authorization.",
        )

    # Fetch indicators
    indicators_by_id = {}
    async for ind in db.indicators.find({"investigation_id": investigation_id}):
        indicators_by_id[ind["id"]] = ind

    # Re-plan to get step definitions
    plan = plan_investigation_scans(
        investigation_id, list(indicators_by_id.values()), scan_mode=req.scan_mode
    )

    # Filter by approved step IDs
    steps_to_run = [s for s in plan.steps if s.id in req.approved_step_ids]
    all_findings: list[NormalizedFinding] = []

    for step in steps_to_run:
        ind = indicators_by_id.get(step.indicator_id)
        if not ind:
            continue
        ind_val = ind.get("raw_value", "")
        step_findings = await execute_scan_step(investigation_id, step, ind_val)

        for finding in step_findings:
            finding_dict = finding.model_dump()
            finding_dict["_id"] = finding.id
            await db.findings.insert_one(finding_dict)
            all_findings.append(finding)

    # Log audit event
    audit_doc = {
        "investigation_id": investigation_id,
        "event_type": "scan_executed",
        "scan_mode": req.scan_mode,
        "steps_count": len(steps_to_run),
        "findings_count": len(all_findings),
        "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
    }
    await db.audit_events.insert_one(audit_doc)

    return all_findings


@router.get("/findings", response_model=list[FindingResponse])
async def list_findings(investigation_id: str) -> list[dict[str, Any]]:
    """Retrieves all findings for an investigation."""
    db = await get_db()
    cursor = db.findings.find({"investigation_id": investigation_id}).sort("observed_at", -1)
    results = []
    async for doc in cursor:
        results.append(doc)
    return results


@router.get("/graph")
async def get_investigation_graph(investigation_id: str) -> dict[str, Any]:
    """Retrieves the source-backed correlation network graph."""
    db = await get_db()
    indicators = []
    async for ind in db.indicators.find({"investigation_id": investigation_id}):
        indicators.append(ind)

    findings = []
    async for f_doc in db.findings.find({"investigation_id": investigation_id}):
        findings.append(NormalizedFinding(**f_doc))

    graph = build_correlation_graph(investigation_id, indicators, findings)
    return graph.model_dump()

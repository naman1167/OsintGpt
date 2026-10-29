"""
OpenTrace Local — Reports API Router.

Generates HTML, JSON, and Scam Evidence Pack export formats.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Response

from app.db import get_db
from app.export.html_exporter import generate_html_report
from app.export.json_exporter import generate_json_export
from app.export.scam_pack import generate_scam_evidence_pack
from app.schemas.finding import NormalizedFinding

router = APIRouter(prefix="/api/investigations/{investigation_id}/reports", tags=["reports"])


async def _get_investigation_bundle(
    investigation_id: str,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[NormalizedFinding]]:
    db = await get_db()
    inv = await db.investigations.find_one({"id": investigation_id})
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")

    indicators = []
    async for ind in db.indicators.find({"investigation_id": investigation_id}):
        indicators.append(ind)

    findings = []
    async for f_doc in db.findings.find({"investigation_id": investigation_id}):
        findings.append(NormalizedFinding(**f_doc))

    return inv, indicators, findings


@router.get("/html")
async def get_html_report_endpoint(investigation_id: str) -> Response:
    """Returns standalone HTML investigation evidence report."""
    inv, indicators, findings = await _get_investigation_bundle(investigation_id)
    html_content = generate_html_report(inv, indicators, findings)
    return Response(content=html_content, media_type="text/html")


@router.get("/json")
async def get_json_export_endpoint(investigation_id: str) -> dict[str, Any]:
    """Returns complete JSON evidence bundle."""
    inv, indicators, findings = await _get_investigation_bundle(investigation_id)
    return generate_json_export(inv, indicators, findings)


@router.get("/scam-pack")
async def get_scam_evidence_pack_endpoint(investigation_id: str) -> dict[str, Any]:
    """Returns the structured Scam Evidence Pack."""
    inv, indicators, findings = await _get_investigation_bundle(investigation_id)
    return generate_scam_evidence_pack(inv, indicators, findings)

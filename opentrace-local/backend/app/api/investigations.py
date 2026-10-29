"""
OpenTrace Local — Investigations API Router.

Full CRUD operations for OSINT cases with permanent data deletion.
"""

from __future__ import annotations

import datetime
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.db import get_db
from app.normalization.normalizers import detect_and_normalize_indicator
from app.schemas.investigation import (
    InvestigationCreate,
    InvestigationResponse,
    InvestigationUpdate,
)

router = APIRouter(prefix="/api/investigations", tags=["investigations"])


@router.post("", response_model=InvestigationResponse)
async def create_investigation(req: InvestigationCreate) -> dict[str, Any]:
    """Creates a new OSINT investigation."""
    db = await get_db()
    inv_id = str(uuid.uuid4())[:8]
    now_str = datetime.datetime.now(datetime.UTC).isoformat()

    doc = {
        "_id": inv_id,
        "id": inv_id,
        "name": req.name.strip(),
        "purpose": req.purpose,
        "authorization_acknowledged": req.authorization_acknowledged,
        "status": "active",
        "notes": req.notes,
        "created_at": now_str,
        "updated_at": now_str,
    }
    await db.investigations.insert_one(doc)

    # Insert any initial indicators
    for ind in req.initial_indicators:
        ind_type, norm_val, val_hash = detect_and_normalize_indicator(ind.raw_value)
        ind_doc = {
            "_id": str(uuid.uuid4())[:8],
            "id": str(uuid.uuid4())[:8],
            "investigation_id": inv_id,
            "type": ind.type or ind_type,
            "raw_value": ind.raw_value.strip(),
            "normalized_value": norm_val,
            "value_hash": val_hash,
            "notes": ind.notes,
            "created_at": now_str,
        }
        await db.indicators.insert_one(ind_doc)

    doc["indicators_count"] = len(req.initial_indicators)
    doc["findings_count"] = 0
    return doc


@router.get("", response_model=list[InvestigationResponse])
async def list_investigations(
    status: str | None = Query(None, description="Filter by status (active, archived)"),
) -> list[dict[str, Any]]:
    """Lists investigations with summary metrics."""
    db = await get_db()
    query: dict[str, Any] = {"status": {"$ne": "deleted"}}
    if status:
        query["status"] = status

    cursor = db.investigations.find(query).sort("created_at", -1)
    results = []
    async for doc in cursor:
        inv_id = doc["id"]
        doc["indicators_count"] = await db.indicators.count_documents({"investigation_id": inv_id})
        doc["findings_count"] = await db.findings.count_documents({"investigation_id": inv_id})
        results.append(doc)
    return results


@router.get("/{investigation_id}", response_model=InvestigationResponse)
async def get_investigation(investigation_id: str) -> dict[str, Any]:
    """Retrieves a single investigation."""
    db = await get_db()
    doc = await db.investigations.find_one({"id": investigation_id, "status": {"$ne": "deleted"}})
    if not doc:
        raise HTTPException(status_code=404, detail="Investigation not found")

    res_dict = dict(doc)
    res_dict["indicators_count"] = await db.indicators.count_documents(
        {"investigation_id": investigation_id}
    )
    res_dict["findings_count"] = await db.findings.count_documents(
        {"investigation_id": investigation_id}
    )
    return res_dict


@router.patch("/{investigation_id}", response_model=InvestigationResponse)
async def update_investigation(investigation_id: str, req: InvestigationUpdate) -> dict[str, Any]:
    """Updates investigation metadata."""
    db = await get_db()
    update_data: dict[str, Any] = {"updated_at": datetime.datetime.now(datetime.UTC).isoformat()}
    if req.name is not None:
        update_data["name"] = req.name.strip()
    if req.notes is not None:
        update_data["notes"] = req.notes
    if req.status is not None:
        update_data["status"] = req.status

    res = await db.investigations.find_one_and_update(
        {"id": investigation_id},
        {"$set": update_data},
        return_document=True,
    )
    if not res:
        raise HTTPException(status_code=404, detail="Investigation not found")

    res_dict = dict(res)
    res_dict["indicators_count"] = await db.indicators.count_documents(
        {"investigation_id": investigation_id}
    )
    res_dict["findings_count"] = await db.findings.count_documents(
        {"investigation_id": investigation_id}
    )
    return res_dict


@router.delete("/{investigation_id}")
async def delete_investigation(investigation_id: str) -> dict[str, Any]:
    """Permanently deletes an investigation, its indicators, findings, and evidence files."""
    db = await get_db()
    res = await db.investigations.delete_one({"id": investigation_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Investigation not found")

    # Cascade delete
    await db.indicators.delete_many({"investigation_id": investigation_id})
    await db.findings.delete_many({"investigation_id": investigation_id})
    await db.evidence_files.delete_many({"investigation_id": investigation_id})
    await db.relationships.delete_many({"investigation_id": investigation_id})
    await db.provider_runs.delete_many({"investigation_id": investigation_id})

    return {"deleted": True, "investigation_id": investigation_id}

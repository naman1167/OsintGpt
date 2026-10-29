"""
OpenTrace Local — Indicators API Router.
"""

from __future__ import annotations

import datetime
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException

from app.db import get_db
from app.normalization.normalizers import detect_and_normalize_indicator
from app.schemas.indicator import IndicatorCreate, IndicatorResponse

router = APIRouter(prefix="/api/investigations/{investigation_id}/indicators", tags=["indicators"])


@router.post("", response_model=IndicatorResponse)
async def add_indicator(investigation_id: str, req: IndicatorCreate) -> dict[str, Any]:
    """Adds a new normalized indicator to an investigation."""
    db = await get_db()
    inv = await db.investigations.find_one({"id": investigation_id})
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")

    detected_type, norm_val, val_hash = detect_and_normalize_indicator(req.raw_value)
    ind_id = str(uuid.uuid4())[:8]
    now_str = datetime.datetime.now(datetime.UTC).isoformat()

    doc = {
        "_id": ind_id,
        "id": ind_id,
        "investigation_id": investigation_id,
        "type": req.type or detected_type,
        "raw_value": req.raw_value.strip(),
        "normalized_value": norm_val,
        "value_hash": val_hash,
        "notes": req.notes,
        "created_at": now_str,
    }
    await db.indicators.insert_one(doc)
    return doc


@router.get("", response_model=list[IndicatorResponse])
async def list_indicators(investigation_id: str) -> list[dict[str, Any]]:
    """Lists all indicators for an investigation."""
    db = await get_db()
    cursor = db.indicators.find({"investigation_id": investigation_id}).sort("created_at", 1)
    results = []
    async for doc in cursor:
        results.append(doc)
    return results


@router.delete("/{indicator_id}")
async def delete_indicator(investigation_id: str, indicator_id: str) -> dict[str, Any]:
    """Deletes an indicator and its related findings."""
    db = await get_db()
    res = await db.indicators.delete_one({"id": indicator_id, "investigation_id": investigation_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Indicator not found")

    await db.findings.delete_many({"indicator_id": indicator_id})
    return {"deleted": True, "indicator_id": indicator_id}

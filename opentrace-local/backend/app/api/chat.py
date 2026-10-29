"""
OpenTrace Local — AI Chat & Natural Language Router.

Processes conversational user queries with Gemini AI, automatically extracts
and persists indicators, and constructs scan execution plans.
"""

from __future__ import annotations

import datetime
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.gemini_service import process_chat_message
from app.db import get_db
from app.normalization.normalizers import detect_and_normalize_indicator
from app.orchestrator.scan_planner import plan_investigation_scans
from app.schemas.scan import ScanMode, ScanPlanResponse

router = APIRouter(prefix="/api/investigations/{investigation_id}/chat", tags=["chat"])


class ChatMessageRequest(BaseModel):
    message: str = Field(description="Raw user message in any language/format")
    history: list[dict[str, str]] | None = Field(default=None, description="Recent conversation turns")
    scan_mode: ScanMode = Field(default="Local-tools scan")


class ChatMessageResponse(BaseModel):
    reply: str
    intent: str
    extracted_indicators: list[dict[str, Any]]
    scan_plan: ScanPlanResponse | None = None


@router.post("", response_model=ChatMessageResponse)
async def handle_chat_message(
    investigation_id: str,
    req: ChatMessageRequest,
) -> dict[str, Any]:
    db = await get_db()
    inv = await db.investigations.find_one({"id": investigation_id})
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")

    # 1. Process message with Gemini AI (or local NLP fallback)
    ai_result = await process_chat_message(
        user_message=req.message,
        conversation_history=req.history,
    )

    extracted = ai_result.get("extracted_indicators", [])
    created_indicators: list[dict[str, Any]] = []

    # 2. Persist extracted indicators in database
    for item in extracted:
        raw_val = item.get("value", "").strip()
        user_type = item.get("type", "")
        if not raw_val:
            continue

        detected_type, norm_val, val_hash = detect_and_normalize_indicator(raw_val)
        final_type = user_type or detected_type
        ind_id = str(uuid.uuid4())[:8]
        now_str = datetime.datetime.now(datetime.UTC).isoformat()

        # Check if already exists in this investigation
        existing = await db.indicators.find_one({
            "investigation_id": investigation_id,
            "value_hash": val_hash,
        })
        if existing:
            created_indicators.append(existing)
            continue

        doc = {
            "_id": ind_id,
            "id": ind_id,
            "investigation_id": investigation_id,
            "type": final_type,
            "raw_value": raw_val,
            "normalized_value": norm_val,
            "value_hash": val_hash,
            "notes": f"Extracted by AI from: '{req.message[:50]}'",
            "created_at": now_str,
        }
        await db.indicators.insert_one(doc)
        created_indicators.append(doc)

    # 3. If any indicators exist, generate a scan plan
    all_indicators_cursor = db.indicators.find({"investigation_id": investigation_id})
    all_indicators = [doc async for doc in all_indicators_cursor]

    scan_plan = None
    if all_indicators:
        scan_plan = plan_investigation_scans(
            investigation_id=investigation_id,
            indicators=all_indicators,
            scan_mode=req.scan_mode,
        )

    return {
        "reply": ai_result.get("reply", "Understood. Planning investigation checks..."),
        "intent": ai_result.get("intent", "investigate"),
        "extracted_indicators": created_indicators,
        "scan_plan": scan_plan.model_dump() if scan_plan else None,
    }

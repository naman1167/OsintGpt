"""
Investigation repository — top-level investigation lifecycle record.
Links clues, tool runs, evidence, and report into a single document.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, cast

from app.storage.mongodb import is_available

_mem_store: dict[str, dict[str, Any]] = {}


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _collection() -> Any:
    if is_available():
        from app.storage.mongodb import get_collection

        return get_collection("investigations")
    return None


def create(
    conversation_id: str,
    *,
    clues: list[dict[str, Any]] | None = None,
    plan_steps: list[str] | None = None,
) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "investigation_id": str(uuid.uuid4()),
        "conversation_id": conversation_id,
        "status": "planning",
        "clues": clues or [],
        "plan_steps": plan_steps or [],
        "tool_run_ids": [],
        "evidence_ids": [],
        "report": None,
        "created_at": _now(),
        "updated_at": _now(),
    }

    col = _collection()
    if col is not None:
        col.insert_one({**doc, "_id": doc["investigation_id"]})
    else:
        _mem_store[doc["investigation_id"]] = doc

    return doc


def get_by_conversation(conversation_id: str) -> dict[str, Any] | None:
    col = _collection()
    if col is not None:
        result = col.find_one(
            {"conversation_id": conversation_id, "status": {"$ne": "deleted"}}, {"_id": 0}
        )
        return cast(dict[str, Any] | None, result)
    for doc in _mem_store.values():
        if doc["conversation_id"] == conversation_id and doc["status"] != "deleted":
            return doc
    return None


def update(investigation_id: str, updates: dict[str, Any]) -> None:
    updates["updated_at"] = _now()
    col = _collection()
    if col is not None:
        col.update_one({"investigation_id": investigation_id}, {"$set": updates})
        return
    doc = _mem_store.get(investigation_id)
    if doc:
        doc.update(updates)


def push_tool_run_id(investigation_id: str, run_id: str) -> None:
    col = _collection()
    if col is not None:
        col.update_one(
            {"investigation_id": investigation_id},
            {"$push": {"tool_run_ids": run_id}, "$set": {"updated_at": _now()}},
        )
        return
    doc = _mem_store.get(investigation_id)
    if doc:
        doc.setdefault("tool_run_ids", []).append(run_id)


def push_evidence_id(investigation_id: str, evidence_id: str) -> None:
    col = _collection()
    if col is not None:
        col.update_one(
            {"investigation_id": investigation_id},
            {"$push": {"evidence_ids": evidence_id}, "$set": {"updated_at": _now()}},
        )
        return
    doc = _mem_store.get(investigation_id)
    if doc:
        doc.setdefault("evidence_ids", []).append(evidence_id)

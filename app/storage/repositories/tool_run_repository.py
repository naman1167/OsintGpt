"""
Tool-run repository — records each external tool invocation for audit and replay.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, cast

from app.storage.mongodb import is_available

_mem_store: dict[str, list[dict[str, Any]]] = {}  # keyed by conversation_id


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _collection() -> Any:
    if is_available():
        from app.storage.mongodb import get_collection

        return get_collection("tool_runs")
    return None


def record_tool_run(
    conversation_id: str,
    tool_name: str,
    input_summary: str,
    *,
    status: str = "running",
    output_summary: str = "",
    evidence_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Create a tool-run record."""
    doc: dict[str, Any] = {
        "run_id": str(uuid.uuid4()),
        "conversation_id": conversation_id,
        "tool_name": tool_name,
        "input_summary": input_summary,
        "status": status,
        "output_summary": output_summary,
        "evidence_ids": evidence_ids or [],
        "started_at": _now(),
        "finished_at": None,
    }

    col = _collection()
    if col is not None:
        col.insert_one({**doc, "_id": doc["run_id"]})
    else:
        _mem_store.setdefault(conversation_id, []).append(doc)

    return doc


def finish_tool_run(
    run_id: str,
    *,
    status: str = "complete",
    output_summary: str = "",
    evidence_ids: list[str] | None = None,
) -> None:
    """Mark a tool run as finished."""
    now = _now()
    updates: dict[str, Any] = {
        "status": status,
        "output_summary": output_summary,
        "finished_at": now,
    }
    if evidence_ids is not None:
        updates["evidence_ids"] = evidence_ids

    col = _collection()
    if col is not None:
        col.update_one({"run_id": run_id}, {"$set": updates})
        return

    # In-memory: find across all conversations
    for runs in _mem_store.values():
        for run in runs:
            if run.get("run_id") == run_id:
                run.update(updates)
                return


def list_by_conversation(conversation_id: str) -> list[dict[str, Any]]:
    col = _collection()
    if col is not None:
        return cast(
            list[dict[str, Any]],
            list(col.find({"conversation_id": conversation_id}, {"_id": 0}).sort("started_at", 1)),
        )
    return list(_mem_store.get(conversation_id, []))

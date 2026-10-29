"""
Audit-event repository — immutable audit trail for all investigative actions.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, cast

from app.storage.mongodb import is_available

_mem_store: list[dict[str, Any]] = []


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _collection() -> Any:
    if is_available():
        from app.storage.mongodb import get_collection

        return get_collection("audit_events")
    return None


def log_event(
    event_type: str,
    *,
    conversation_id: str | None = None,
    actor: str = "system",
    details: str = "",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append an immutable audit event."""
    doc: dict[str, Any] = {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "conversation_id": conversation_id,
        "actor": actor,
        "details": details,
        "metadata": metadata or {},
        "created_at": _now(),
    }

    col = _collection()
    if col is not None:
        col.insert_one({**doc, "_id": doc["event_id"]})
    else:
        _mem_store.append(doc)

    return doc


def list_by_conversation(conversation_id: str, limit: int = 200) -> list[dict[str, Any]]:
    col = _collection()
    if col is not None:
        return cast(
            "list[dict[str, Any]]",
            list(
                col.find({"conversation_id": conversation_id}, {"_id": 0})
                .sort("created_at", -1)
                .limit(limit)
            ),
        )
    return [e for e in reversed(_mem_store) if e.get("conversation_id") == conversation_id][:limit]


def list_recent(limit: int = 50) -> list[dict[str, Any]]:
    col = _collection()
    if col is not None:
        return cast(
            "list[dict[str, Any]]",
            list(col.find({}, {"_id": 0}).sort("created_at", -1).limit(limit)),
        )
    return list(reversed(_mem_store))[:limit]

"""
Conversation repository.

Provides a thin abstraction over storage backends (MongoDB or in-memory dict).
All returned documents use plain Python dicts — no ORM objects.

When MongoDB is unavailable the repository automatically falls back to
an in-memory dict store so unit tests and local development work without
a running MongoDB instance.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, cast

from app.storage.mongodb import is_available

# ── In-memory fallback store (process-local, non-persistent) ──────────────────

_mem_store: dict[str, dict[str, Any]] = {}


# ── Helpers ───────────────────────────────────────────────────────────────────


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _new_id() -> str:
    return str(uuid.uuid4())


def _collection() -> Any:
    """Return MongoDB collection or None when falling back to in-memory."""
    if is_available():
        from app.storage.mongodb import get_collection

        return get_collection("conversations")
    return None


# ── Public API ────────────────────────────────────────────────────────────────


def create(
    *,
    title: str = "New Investigation",
    purpose: str = "",
    initial_message: str = "",
    status: str = "active",
    phase: str = "idle",
) -> dict[str, Any]:
    """Create and persist a new conversation document."""
    doc: dict[str, Any] = {
        "conversation_id": _new_id(),
        "title": title,
        "purpose": purpose,
        "initial_message": initial_message,
        "status": status,
        "phase": phase,
        "created_at": _now(),
        "updated_at": _now(),
        "clues": [],
        "plan": None,
        "activity": [],
        "report": None,
    }

    col = _collection()
    if col is not None:
        col.insert_one({**doc, "_id": doc["conversation_id"]})
    else:
        _mem_store[doc["conversation_id"]] = doc

    return doc


def get_by_id(conversation_id: str) -> dict[str, Any] | None:
    """Retrieve a conversation by ID.  Returns None if not found."""
    col = _collection()
    if col is not None:
        result = col.find_one({"conversation_id": conversation_id})
        if result:
            result.pop("_id", None)
        return cast("dict[str, Any] | None", result)
    return _mem_store.get(conversation_id)


def update(conversation_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
    """Partial update of a conversation document."""
    updates["updated_at"] = _now()

    col = _collection()
    if col is not None:
        col.update_one(
            {"conversation_id": conversation_id},
            {"$set": updates},
        )
        return get_by_id(conversation_id)

    # In-memory path
    doc = _mem_store.get(conversation_id)
    if doc is None:
        return None
    doc.update(updates)
    return doc


def set_phase(conversation_id: str, phase: str) -> None:
    """Convenience: update the phase field."""
    update(conversation_id, {"phase": phase})


def set_plan(conversation_id: str, plan: dict[str, Any]) -> None:
    """Persist the generated investigation plan."""
    update(conversation_id, {"plan": plan, "phase": "approval"})


def set_report(conversation_id: str, report: dict[str, Any]) -> None:
    """Persist the final investigation report."""
    update(conversation_id, {"report": report, "phase": "done", "status": "complete"})


def append_activity(conversation_id: str, activity_item: dict[str, Any]) -> None:
    """Append one activity item to the activity timeline."""
    col = _collection()
    if col is not None:
        col.update_one(
            {"conversation_id": conversation_id},
            {
                "$push": {"activity": activity_item},
                "$set": {"updated_at": _now()},
            },
        )
        return

    doc = _mem_store.get(conversation_id)
    if doc is not None:
        doc.setdefault("activity", []).append(activity_item)
        doc["updated_at"] = _now()


def update_activity_item(
    conversation_id: str, label: str, status: str, badge: str = "", detail: str = ""
) -> None:
    """Update or append an activity item identified by label."""
    col = _collection()
    now = _now()

    new_item = {"label": label, "status": status, "badge": badge, "detail": detail}

    if col is not None:
        # Try to update in-place; push if not found
        result = col.update_one(
            {"conversation_id": conversation_id, "activity.label": label},
            {"$set": {"activity.$": new_item, "updated_at": now}},
        )
        if result.matched_count == 0:
            col.update_one(
                {"conversation_id": conversation_id},
                {"$push": {"activity": new_item}, "$set": {"updated_at": now}},
            )
        return

    doc = _mem_store.get(conversation_id)
    if doc is not None:
        activities: list[dict[str, Any]] = doc.setdefault("activity", [])
        for item in activities:
            if item.get("label") == label:
                item.update(new_item)
                break
        else:
            activities.append(new_item)
        doc["updated_at"] = now


def list_all() -> list[dict[str, Any]]:
    """List all conversations (most recent first)."""
    col = _collection()
    if col is not None:
        docs = list(col.find({}, {"_id": 0}).sort("created_at", -1).limit(200))
        return cast("list[dict[str, Any]]", docs)
    return sorted(_mem_store.values(), key=lambda d: d.get("created_at", ""), reverse=True)


def delete(conversation_id: str) -> None:
    """Soft-delete a conversation."""
    update(conversation_id, {"status": "deleted"})

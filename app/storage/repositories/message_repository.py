"""
Message repository — persists individual chat messages.
Falls back to in-memory list keyed by conversation_id when MongoDB is unavailable.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, cast

from app.storage.mongodb import is_available

_mem_store: dict[str, list[dict[str, Any]]] = {}


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _collection() -> Any:
    if is_available():
        from app.storage.mongodb import get_collection

        return get_collection("messages")
    return None


def add_message(
    conversation_id: str,
    role: str,
    content: str,
    *,
    message_type: str = "text",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append a message to a conversation's message log."""
    doc: dict[str, Any] = {
        "message_id": str(uuid.uuid4()),
        "conversation_id": conversation_id,
        "role": role,  # "user" | "ai" | "system"
        "content": content,
        "message_type": message_type,
        "metadata": metadata or {},
        "created_at": _now(),
    }

    col = _collection()
    if col is not None:
        col.insert_one({**doc, "_id": doc["message_id"]})
    else:
        _mem_store.setdefault(conversation_id, []).append(doc)

    return doc


def list_by_conversation(conversation_id: str) -> list[dict[str, Any]]:
    """Return all messages for a conversation in chronological order."""
    col = _collection()
    if col is not None:
        return cast(
            list[dict[str, Any]],
            list(col.find({"conversation_id": conversation_id}, {"_id": 0}).sort("created_at", 1)),
        )
    return list(_mem_store.get(conversation_id, []))


def delete_by_conversation(conversation_id: str) -> None:
    """Remove all messages for a conversation."""
    col = _collection()
    if col is not None:
        col.delete_many({"conversation_id": conversation_id})
    else:
        _mem_store.pop(conversation_id, None)

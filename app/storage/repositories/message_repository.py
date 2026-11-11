"""
Message repository — persists individual chat messages into SQLite via SQLAlchemy.
Maintains an in-memory process cache for low-latency retrieval.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from app.db import SessionLocal
from app.models import ChatMessage, Conversation

_mem_store: dict[str, list[dict[str, Any]]] = {}


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _to_dict(model: ChatMessage) -> dict[str, Any]:
    meta: dict[str, Any] = {}
    if model.metadata_json:
        try:
            meta = json.loads(model.metadata_json)
        except Exception:
            meta = {}

    return {
        "message_id": model.message_id,
        "conversation_id": model.conversation_id,
        "case_id": model.case_id,
        "role": model.role,
        "content": model.content,
        "message_type": model.message_type,
        "metadata": meta,
        "created_at": model.created_at.isoformat() if model.created_at else _now(),
    }


def add_message(
    conversation_id: str,
    role: str,
    content: str,
    *,
    message_type: str = "text",
    metadata: dict[str, Any] | None = None,
    case_id: int | None = None,
    db: Any | None = None,
) -> dict[str, Any]:
    """Append a message to a conversation's message log in SQLite."""
    msg_id = str(uuid.uuid4())
    doc: dict[str, Any] = {
        "message_id": msg_id,
        "conversation_id": conversation_id,
        "case_id": case_id,
        "role": role,
        "content": content,
        "message_type": message_type,
        "metadata": metadata or {},
        "created_at": _now(),
    }

    _mem_store.setdefault(conversation_id, []).append(doc)

    def _persist(session: Any) -> None:
        parent_conv = session.query(Conversation).filter(Conversation.id == conversation_id).first()
        if not parent_conv:
            parent_conv = Conversation(
                id=conversation_id,
                case_id=case_id,
                title="Investigation Chat",
                initial_message=content[:120] if role == "user" else "",
            )
            session.add(parent_conv)
            session.flush()

        msg_record = ChatMessage(
            message_id=msg_id,
            conversation_id=conversation_id,
            case_id=case_id or parent_conv.case_id,
            role=role,
            content=content,
            message_type=message_type,
            metadata_json=json.dumps(metadata or {}),
        )
        session.add(msg_record)
        session.commit()

    try:
        if db is not None:
            _persist(db)
        else:
            with SessionLocal() as session:
                _persist(session)
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("SQLite add_message fallback: %s", exc)

    return doc


def list_by_conversation(conversation_id: str, db: Any | None = None) -> list[dict[str, Any]]:
    """Return all messages for a conversation in chronological order."""
    if conversation_id in _mem_store and _mem_store[conversation_id]:
        return list(_mem_store[conversation_id])

    def _query(session: Any) -> list[dict[str, Any]]:
        rows = (
            session.query(ChatMessage)
            .filter(ChatMessage.conversation_id == conversation_id)
            .order_by(ChatMessage.id.asc())
            .all()
        )
        if rows:
            docs = [_to_dict(r) for r in rows]
            _mem_store[conversation_id] = docs
            return list(docs)
        return []

    try:
        if db is not None:
            res = _query(db)
            if res:
                return res
        else:
            with SessionLocal() as session:
                res = _query(session)
                if res:
                    return res
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("SQLite list_by_conversation fallback: %s", exc)

    return list(_mem_store.get(conversation_id, []))


def delete_by_conversation(conversation_id: str) -> None:
    """Remove all messages for a conversation from SQLite."""
    _mem_store.pop(conversation_id, None)
    try:
        with SessionLocal() as db:
            db.query(ChatMessage).filter(ChatMessage.conversation_id == conversation_id).delete()
            db.commit()
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("SQLite delete_by_conversation fallback: %s", exc)

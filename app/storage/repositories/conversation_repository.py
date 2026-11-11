"""
Conversation repository.

Persists conversation records using SQLite via SQLAlchemy with in-memory caching.
Seamlessly falls back to pure in-memory if the database session is unavailable.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any, cast

from app.db import SessionLocal
from app.models import Conversation

# Process-local cache for fast access
_mem_store: dict[str, dict[str, Any]] = {}


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _new_id() -> str:
    return str(uuid.uuid4())


def _to_dict(model: Conversation) -> dict[str, Any]:
    """Convert an ORM Conversation instance to a standard dict."""
    state_data: dict[str, Any] = {}
    if model.state_json:
        try:
            state_data = json.loads(model.state_json)
        except Exception:
            state_data = {}

    return {
        "conversation_id": model.id,
        "workspace_id": model.workspace_id,
        "case_id": model.case_id,
        "title": model.title,
        "purpose": model.purpose,
        "initial_message": model.initial_message,
        "status": model.status,
        "phase": model.phase,
        "created_at": model.created_at.isoformat() if model.created_at else _now(),
        "updated_at": model.updated_at.isoformat() if model.updated_at else _now(),
        "clues": state_data.get("clues", []),
        "plan": state_data.get("plan"),
        "activity": state_data.get("activity", []),
        "report": state_data.get("report"),
    }


def create(
    *,
    title: str = "New Investigation",
    purpose: str = "",
    initial_message: str = "",
    status: str = "active",
    phase: str = "idle",
    conversation_id: str | None = None,
    workspace_id: str | None = None,
    case_id: int | None = None,
    db: Any | None = None,
) -> dict[str, Any]:
    """Create and persist a new conversation record in SQLite."""
    cid = conversation_id or _new_id()
    doc: dict[str, Any] = {
        "conversation_id": cid,
        "workspace_id": workspace_id,
        "case_id": case_id,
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

    _mem_store[cid] = doc

    def _persist(session: Any) -> None:
        existing = session.query(Conversation).filter(Conversation.id == cid).first()
        if not existing:
            conv = Conversation(
                id=cid,
                workspace_id=workspace_id,
                case_id=case_id,
                title=title,
                purpose=purpose,
                initial_message=initial_message,
                status=status,
                phase=phase,
                state_json=json.dumps({
                    "clues": [],
                    "plan": None,
                    "activity": [],
                    "report": None,
                }),
            )
            session.add(conv)
            session.commit()

    try:
        if db is not None:
            _persist(db)
        else:
            with SessionLocal() as session:
                _persist(session)
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("SQLite conversation create fallback: %s", exc)

    return doc


def get_by_id(conversation_id: str, db: Any | None = None) -> dict[str, Any] | None:
    """Retrieve a conversation by ID from cache or SQLite."""
    if conversation_id in _mem_store:
        return _mem_store[conversation_id]

    try:
        if db is not None:
            conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
            if conv:
                d = _to_dict(conv)
                _mem_store[conversation_id] = d
                return d
        else:
            with SessionLocal() as session:
                conv = session.query(Conversation).filter(Conversation.id == conversation_id).first()
                if conv:
                    d = _to_dict(conv)
                    _mem_store[conversation_id] = d
                    return d
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("SQLite conversation get_by_id fallback: %s", exc)

    return None


def update(conversation_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
    """Partial update of a conversation document in memory and SQLite."""
    now_str = _now()
    updates["updated_at"] = now_str

    doc = _mem_store.get(conversation_id)
    if doc is not None:
        doc.update(updates)
    else:
        doc = get_by_id(conversation_id)
        if doc is not None:
            doc.update(updates)

    try:
        with SessionLocal() as db:
            conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
            if conv:
                if "title" in updates:
                    conv.title = updates["title"]
                if "purpose" in updates:
                    conv.purpose = updates["purpose"]
                if "phase" in updates:
                    conv.phase = updates["phase"]
                if "status" in updates:
                    conv.status = updates["status"]
                if "case_id" in updates and updates["case_id"] is not None:
                    conv.case_id = updates["case_id"]

                # Merge state components into state_json
                curr_state: dict[str, Any] = {}
                if conv.state_json:
                    try:
                        curr_state = json.loads(conv.state_json)
                    except Exception:
                        curr_state = {}

                for state_key in ("clues", "plan", "activity", "report"):
                    if state_key in updates:
                        curr_state[state_key] = updates[state_key]

                conv.state_json = json.dumps(curr_state)
                db.commit()
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("SQLite conversation update fallback: %s", exc)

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
    doc = get_by_id(conversation_id)
    if doc is not None:
        activities = doc.setdefault("activity", [])
        activities.append(activity_item)
        update(conversation_id, {"activity": activities})


def update_activity_item(
    conversation_id: str, label: str, status: str, badge: str = "", detail: str = ""
) -> None:
    """Update or append an activity item identified by label."""
    doc = get_by_id(conversation_id)
    if doc is not None:
        activities: list[dict[str, Any]] = doc.setdefault("activity", [])
        new_item = {"label": label, "status": status, "badge": badge, "detail": detail}
        for item in activities:
            if item.get("label") == label:
                item.update(new_item)
                break
        else:
            activities.append(new_item)
        update(conversation_id, {"activity": activities})


def list_all(
    workspace_id: str | None = None,
    include_unowned: bool = True,
) -> list[dict[str, Any]]:
    """List active conversations scoped to workspace_id when provided (most recent first)."""
    from sqlalchemy import or_

    def _allowed(item_ws: str | None) -> bool:
        if workspace_id is None:
            return True
        if item_ws == workspace_id:
            return True
        return include_unowned and item_ws is None

    try:
        with SessionLocal() as db:
            query = db.query(Conversation).filter(Conversation.status != "deleted")
            if workspace_id is not None:
                if include_unowned:
                    query = query.filter(
                        or_(Conversation.workspace_id == workspace_id, Conversation.workspace_id.is_(None))
                    )
                else:
                    query = query.filter(Conversation.workspace_id == workspace_id)
            rows = query.order_by(Conversation.updated_at.desc()).limit(200).all()
            if rows or workspace_id is not None:
                # Merge any unsynced in-memory items for this workspace while preferring SQLite rows
                db_dicts = [_to_dict(r) for r in rows]
                seen_ids = {d["conversation_id"] for d in db_dicts}
                mem_extra = [
                    d
                    for cid, d in _mem_store.items()
                    if cid not in seen_ids and d.get("status") != "deleted" and _allowed(d.get("workspace_id"))
                ]
                merged = db_dicts + mem_extra
                merged.sort(key=lambda d: d.get("updated_at") or d.get("created_at", ""), reverse=True)
                return merged
    except Exception:
        pass
    return sorted(
        [
            d
            for d in _mem_store.values()
            if d.get("status") != "deleted" and _allowed(d.get("workspace_id"))
        ],
        key=lambda d: d.get("updated_at") or d.get("created_at", ""),
        reverse=True,
    )


def delete(conversation_id: str) -> None:
    """Soft-delete a conversation and purge from memory."""
    if conversation_id in _mem_store:
        _mem_store.pop(conversation_id, None)

    try:
        with SessionLocal() as db:
            conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
            if conv:
                conv.status = "deleted"
                db.commit()
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("SQLite conversation delete fallback: %s", exc)

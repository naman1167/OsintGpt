"""
Evidence repository — stores evidence items collected during an investigation.
Content-addressed: duplicate evidence (same content_hash) is silently deduplicated.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any, cast

from app.storage.mongodb import is_available

_mem_store: dict[str, dict[str, Any]] = {}  # keyed by evidence_id
_hash_index: dict[str, str] = {}  # content_hash → evidence_id


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _collection() -> Any:
    if is_available():
        from app.storage.mongodb import get_collection

        return get_collection("evidence")
    return None


def _compute_hash(data: dict[str, Any]) -> str:
    serialised = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(serialised.encode()).hexdigest()


def upsert_evidence(
    conversation_id: str,
    source: str,
    evidence_type: str,
    data: dict[str, Any],
    *,
    confidence: float = 0.0,
    human_review_status: str = "pending",
) -> dict[str, Any]:
    """Insert evidence, or return existing record if content_hash already exists."""
    content_hash = _compute_hash({"source": source, "type": evidence_type, "data": data})

    col = _collection()
    if col is not None:
        existing = col.find_one({"content_hash": content_hash}, {"_id": 0})
        if existing:
            return cast(dict[str, Any], existing)

        doc: dict[str, Any] = {
            "evidence_id": str(uuid.uuid4()),
            "conversation_id": conversation_id,
            "source": source,
            "evidence_type": evidence_type,
            "data": data,
            "confidence": confidence,
            "human_review_status": human_review_status,
            "content_hash": content_hash,
            "created_at": _now(),
        }
        col.insert_one({**doc, "_id": doc["evidence_id"]})
        return doc

    # In-memory fallback
    if content_hash in _hash_index:
        return _mem_store[_hash_index[content_hash]]

    doc = {
        "evidence_id": str(uuid.uuid4()),
        "conversation_id": conversation_id,
        "source": source,
        "evidence_type": evidence_type,
        "data": data,
        "confidence": confidence,
        "human_review_status": human_review_status,
        "content_hash": content_hash,
        "created_at": _now(),
    }
    _mem_store[doc["evidence_id"]] = doc
    _hash_index[content_hash] = doc["evidence_id"]
    return doc


def list_by_conversation(conversation_id: str) -> list[dict[str, Any]]:
    col = _collection()
    if col is not None:
        return cast(
            list[dict[str, Any]],
            list(col.find({"conversation_id": conversation_id}, {"_id": 0}).sort("created_at", 1)),
        )
    return [e for e in _mem_store.values() if e["conversation_id"] == conversation_id]


def get_by_id(evidence_id: str) -> dict[str, Any] | None:
    col = _collection()
    if col is not None:
        result = col.find_one({"evidence_id": evidence_id}, {"_id": 0})
        return cast(dict[str, Any] | None, result)
    return _mem_store.get(evidence_id)

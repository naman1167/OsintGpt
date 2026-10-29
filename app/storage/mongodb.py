"""
MongoDB connection factory for FraudTrace.

Usage:
    from app.storage.mongodb import get_db, get_collection

    col = get_collection("conversations")
    col.insert_one({...})

The module lazy-initialises the MongoClient on first use.
If MONGODB_URI is empty / None, or if pymongo is not installed,
the module signals STORAGE_BACKEND = "sqlite" so the rest of the
app can fall back to SQLAlchemy / SQLite without crashing.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

log = logging.getLogger(__name__)

if TYPE_CHECKING:
    from pymongo.collection import Collection
    from pymongo.database import Database

# ── Lazy client singleton ─────────────────────────────────────────────────────

_client: Any = None
_database: Any = None
_available: bool = False  # True once a live connection is confirmed


def _init() -> None:
    """Attempt to connect to MongoDB.  Silently degrades if unavailable."""
    global _client, _database, _available

    # Avoid re-initialising
    if _client is not None:
        return

    # Import settings lazily to avoid circular imports at module load time
    from app.config import settings

    uri = getattr(settings, "MONGODB_URI", None)
    db_name = getattr(settings, "MONGODB_DATABASE", "fraudtrace")
    connect_timeout = getattr(settings, "MONGODB_CONNECT_TIMEOUT_MS", 5000)
    server_timeout = getattr(settings, "MONGODB_SERVER_SELECTION_TIMEOUT_MS", 5000)
    max_pool = getattr(settings, "MONGODB_MAX_POOL_SIZE", 10)

    if not uri:
        log.info("MONGODB_URI not configured — using SQLite fallback (STORAGE_BACKEND=sqlite).")
        _available = False
        return

    try:
        from pymongo import MongoClient
        from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
    except ImportError:
        log.warning("pymongo not installed — MongoDB unavailable, using SQLite fallback.")
        _available = False
        return

    try:
        _client = MongoClient(
            uri,
            connectTimeoutMS=connect_timeout,
            serverSelectionTimeoutMS=server_timeout,
            maxPoolSize=max_pool,
            # Do NOT log the full URI — it may contain credentials
        )
        # Issue a lightweight command to confirm connectivity
        _client.admin.command("ping")
        _database = _client[db_name]
        _available = True

        # Ensure indexes exist (idempotent)
        _ensure_indexes()

        log.info("MongoDB connected — database: %s", db_name)
    except (ConnectionFailure, ServerSelectionTimeoutError) as exc:
        # Deliberately not logging `exc` detail as it may contain the URI
        log.warning("MongoDB connection failed (%s) — using SQLite fallback.", type(exc).__name__)
        _client = None
        _database = None
        _available = False
    except Exception as exc:
        log.warning("MongoDB unavailable (%s) — using SQLite fallback.", type(exc).__name__)
        _client = None
        _database = None
        _available = False


def _ensure_indexes() -> None:
    """Create required indexes.  All operations are idempotent."""
    if _database is None:
        return

    indexes: dict[str, list[dict[str, Any]]] = {
        "conversations": [
            {"keys": [("created_at", -1)]},
            {"keys": [("status", 1)]},
        ],
        "messages": [
            {"keys": [("conversation_id", 1), ("created_at", 1)]},
        ],
        "tool_runs": [
            {"keys": [("conversation_id", 1)]},
            {"keys": [("status", 1)]},
        ],
        "evidence": [
            {"keys": [("conversation_id", 1)]},
            {"keys": [("content_hash", 1)], "opts": {"unique": True, "sparse": True}},
        ],
        "audit_events": [
            {"keys": [("conversation_id", 1)]},
            {"keys": [("created_at", -1)]},
        ],
        "investigations": [
            {"keys": [("conversation_id", 1)]},
            {"keys": [("status", 1)]},
        ],
    }

    for collection_name, idx_list in indexes.items():
        col = _database[collection_name]
        for idx in idx_list:
            keys = idx["keys"]
            opts = idx.get("opts", {})
            col.create_index(keys, **opts)


# ── Public API ────────────────────────────────────────────────────────────────


def is_available() -> bool:
    """Return True if MongoDB is connected and ready."""
    _init()
    return _available


def get_database() -> Database[Any]:
    """Return the MongoDB database handle.  Raises RuntimeError if unavailable."""
    _init()
    if not _available or _database is None:
        raise RuntimeError("MongoDB is not available.  Set MONGODB_URI to enable MongoDB storage.")
    return _database


def get_collection(name: str) -> Collection[Any]:
    """Return a named collection.  Raises RuntimeError if MongoDB is unavailable."""
    return get_database()[name]


def close() -> None:
    """Close the MongoDB connection (called on app shutdown)."""
    global _client, _database, _available
    if _client is not None:
        try:
            _client.close()
        except Exception:
            pass
        _client = None
        _database = None
        _available = False

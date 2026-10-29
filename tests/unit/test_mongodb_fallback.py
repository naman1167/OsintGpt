"""
Tests that verify MongoDB falls back gracefully when unavailable.
"""

import pytest

from app.storage import mongodb as mongo_mod


def test_is_available_returns_false_without_uri(monkeypatch: pytest.MonkeyPatch) -> None:
    """When MONGODB_URI is not set, is_available() must return False."""
    # Reset lazy state
    monkeypatch.setattr(mongo_mod, "_client", None)
    monkeypatch.setattr(mongo_mod, "_database", None)
    monkeypatch.setattr(mongo_mod, "_available", False)

    # Monkeypatch settings to have no URI
    from app.config import settings as s

    monkeypatch.setattr(s, "MONGODB_URI", None)

    result = mongo_mod.is_available()
    assert result is False


def test_get_collection_raises_when_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    """get_collection() must raise RuntimeError when MongoDB is not connected."""
    monkeypatch.setattr(mongo_mod, "_client", None)
    monkeypatch.setattr(mongo_mod, "_database", None)
    monkeypatch.setattr(mongo_mod, "_available", False)

    from app.config import settings as s

    monkeypatch.setattr(s, "MONGODB_URI", None)

    with pytest.raises(RuntimeError, match="MongoDB is not available"):
        mongo_mod.get_collection("conversations")


def test_repositories_work_without_mongodb() -> None:
    """All repositories must operate using in-memory stores when MongoDB is absent."""
    from app.storage.repositories import conversation_repository as conv_repo
    from app.storage.repositories import message_repository as msg_repo

    # Ensure stores start clean
    conv_repo._mem_store.clear()
    msg_repo._mem_store.clear()

    # Create a conversation
    doc = conv_repo.create(title="Fallback test")
    assert doc["conversation_id"]

    # Add a message
    msg = msg_repo.add_message(doc["conversation_id"], "user", "Test fallback")
    assert msg["role"] == "user"

    # Verify retrieval
    retrieved = conv_repo.get_by_id(doc["conversation_id"])
    assert retrieved is not None
    msgs = msg_repo.list_by_conversation(doc["conversation_id"])
    assert len(msgs) == 1

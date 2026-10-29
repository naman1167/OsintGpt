"""
Unit tests for the MongoDB repository layer.
All tests use the in-memory fallback — no live MongoDB required.
"""

from app.storage.repositories import audit_repository as audit_repo
from app.storage.repositories import conversation_repository as conv_repo
from app.storage.repositories import evidence_repository as ev_repo
from app.storage.repositories import investigation_repository as inv_repo
from app.storage.repositories import message_repository as msg_repo
from app.storage.repositories import tool_run_repository as run_repo

# ── Conversation Repository ───────────────────────────────────────────────────


class TestConversationRepository:
    def setup_method(self) -> None:
        # Clear in-memory stores before each test
        conv_repo._mem_store.clear()

    def test_create_returns_doc_with_conversation_id(self) -> None:
        doc = conv_repo.create(title="Test", purpose="Research")
        assert "conversation_id" in doc
        assert doc["title"] == "Test"
        assert doc["phase"] == "idle"

    def test_get_by_id_returns_doc(self) -> None:
        doc = conv_repo.create(title="Test2")
        retrieved = conv_repo.get_by_id(doc["conversation_id"])
        assert retrieved is not None
        assert retrieved["conversation_id"] == doc["conversation_id"]

    def test_get_by_id_returns_none_for_unknown(self) -> None:
        assert conv_repo.get_by_id("nonexistent-id") is None

    def test_update_sets_fields(self) -> None:
        doc = conv_repo.create(title="X")
        updated = conv_repo.update(doc["conversation_id"], {"phase": "approval"})
        assert updated is not None
        assert updated["phase"] == "approval"

    def test_set_phase(self) -> None:
        doc = conv_repo.create(title="Y")
        conv_repo.set_phase(doc["conversation_id"], "running")
        retrieved = conv_repo.get_by_id(doc["conversation_id"])
        assert retrieved is not None
        assert retrieved["phase"] == "running"

    def test_append_activity(self) -> None:
        doc = conv_repo.create(title="Z")
        conv_repo.append_activity(
            doc["conversation_id"], {"label": "Checking domain", "status": "running"}
        )
        retrieved = conv_repo.get_by_id(doc["conversation_id"])
        assert retrieved is not None
        assert len(retrieved.get("activity", [])) == 1

    def test_update_activity_item_upserts(self) -> None:
        doc = conv_repo.create(title="W")
        conv_repo.update_activity_item(
            doc["conversation_id"], "Checking domain", "complete", badge="Done"
        )
        retrieved = conv_repo.get_by_id(doc["conversation_id"])
        assert retrieved is not None
        activity = retrieved.get("activity", [])
        assert len(activity) == 1
        assert activity[0]["status"] == "complete"

    def test_list_all(self) -> None:
        conv_repo.create(title="A")
        conv_repo.create(title="B")
        docs = conv_repo.list_all()
        assert len(docs) >= 2

    def test_delete_soft_deletes(self) -> None:
        doc = conv_repo.create(title="Del")
        conv_repo.delete(doc["conversation_id"])
        retrieved = conv_repo.get_by_id(doc["conversation_id"])
        assert retrieved is not None
        assert retrieved["status"] == "deleted"


# ── Message Repository ────────────────────────────────────────────────────────


class TestMessageRepository:
    def setup_method(self) -> None:
        msg_repo._mem_store.clear()

    def test_add_and_list_messages(self) -> None:
        cid = "conv-123"
        msg_repo.add_message(cid, "user", "Hello")
        msg_repo.add_message(cid, "ai", "Hi back")
        msgs = msg_repo.list_by_conversation(cid)
        assert len(msgs) == 2
        assert msgs[0]["role"] == "user"
        assert msgs[1]["role"] == "ai"

    def test_delete_by_conversation(self) -> None:
        cid = "conv-del"
        msg_repo.add_message(cid, "user", "Msg")
        msg_repo.delete_by_conversation(cid)
        assert msg_repo.list_by_conversation(cid) == []


# ── Evidence Repository ───────────────────────────────────────────────────────


class TestEvidenceRepository:
    def setup_method(self) -> None:
        ev_repo._mem_store.clear()
        ev_repo._hash_index.clear()

    def test_upsert_creates_evidence(self) -> None:
        ev = ev_repo.upsert_evidence("conv-1", "dns_domain", "dns_record", {"a": 1}, confidence=0.7)
        assert "evidence_id" in ev
        assert ev["source"] == "dns_domain"

    def test_upsert_deduplicates(self) -> None:
        ev1 = ev_repo.upsert_evidence("conv-1", "dns", "a", {"x": 1})
        ev2 = ev_repo.upsert_evidence("conv-1", "dns", "a", {"x": 1})
        assert ev1["evidence_id"] == ev2["evidence_id"]

    def test_list_by_conversation(self) -> None:
        ev_repo.upsert_evidence("conv-a", "t1", "t", {"k": 1})
        ev_repo.upsert_evidence("conv-b", "t2", "t", {"k": 2})
        results = ev_repo.list_by_conversation("conv-a")
        assert len(results) == 1
        assert results[0]["conversation_id"] == "conv-a"


# ── Tool Run Repository ───────────────────────────────────────────────────────


class TestToolRunRepository:
    def setup_method(self) -> None:
        run_repo._mem_store.clear()

    def test_record_and_finish_tool_run(self) -> None:
        run = run_repo.record_tool_run("conv-1", "dns_domain", "example.com")
        assert run["status"] == "running"
        run_repo.finish_tool_run(run["run_id"], status="complete", output_summary="2 records")
        runs = run_repo.list_by_conversation("conv-1")
        assert runs[0]["status"] == "complete"
        assert runs[0]["output_summary"] == "2 records"

    def test_list_by_conversation(self) -> None:
        run_repo.record_tool_run("conv-x", "tool_a", "input")
        run_repo.record_tool_run("conv-x", "tool_b", "input2")
        runs = run_repo.list_by_conversation("conv-x")
        assert len(runs) == 2


# ── Audit Repository ──────────────────────────────────────────────────────────


class TestAuditRepository:
    def setup_method(self) -> None:
        audit_repo._mem_store.clear()

    def test_log_and_list_events(self) -> None:
        audit_repo.log_event("plan_approved", conversation_id="conv-1", details="3 steps")
        audit_repo.log_event("tool_executed", conversation_id="conv-1")
        events = audit_repo.list_by_conversation("conv-1")
        assert len(events) == 2

    def test_list_recent(self) -> None:
        audit_repo.log_event("e1")
        audit_repo.log_event("e2")
        recent = audit_repo.list_recent(limit=10)
        assert len(recent) >= 2


# ── Investigation Repository ──────────────────────────────────────────────────


class TestInvestigationRepository:
    def setup_method(self) -> None:
        inv_repo._mem_store.clear()

    def test_create_and_get(self) -> None:
        doc = inv_repo.create("conv-1", clues=[{"type": "phone", "value": "+1234"}])
        assert doc["status"] == "planning"
        retrieved = inv_repo.get_by_conversation("conv-1")
        assert retrieved is not None

    def test_push_tool_run_and_evidence(self) -> None:
        doc = inv_repo.create("conv-2")
        inv_repo.push_tool_run_id(doc["investigation_id"], "run-abc")
        inv_repo.push_evidence_id(doc["investigation_id"], "ev-xyz")
        updated = inv_repo.get_by_conversation("conv-2")
        assert updated is not None
        assert "run-abc" in updated.get("tool_run_ids", [])
        assert "ev-xyz" in updated.get("evidence_ids", [])

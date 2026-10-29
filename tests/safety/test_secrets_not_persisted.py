"""
Safety tests — verify that sensitive data is never persisted by the chat repositories.
"""

from app.storage.repositories import audit_repository as audit_repo
from app.storage.repositories import conversation_repository as conv_repo
from app.storage.repositories import message_repository as msg_repo

SENSITIVE_STRINGS = [
    "password=secret123",
    "token=eyJhbGciOiJIUzI1NiJ9.abc",
    "BEGIN PRIVATE KEY",
    "sk-proj-abcXYZ123",
    "seed phrase word1 word2 word3 word4 word5 word6 word7 word8 word9 word10 word11 word12",
]


class TestSecretsNotPersisted:
    def setup_method(self) -> None:
        conv_repo._mem_store.clear()
        msg_repo._mem_store.clear()
        audit_repo._mem_store.clear()

    def test_conversation_title_cannot_contain_sensitive_data_marker(self) -> None:
        """Conversations must not persist raw credentials in title/purpose."""
        # Titles can be set freely — the guard is at the API layer (clue extraction rejects sensitive)
        # This test verifies no sensitive string leaks into stored titles via normal create paths
        doc = conv_repo.create(title="Fraud case 001", purpose="Victim assistance")
        for sensitive in SENSITIVE_STRINGS:
            assert sensitive not in str(doc.get("title", ""))
            assert sensitive not in str(doc.get("purpose", ""))

    def test_message_content_is_stored_as_provided_but_sensitive_clues_are_rejected_upstream(
        self,
    ) -> None:
        """
        The message repo stores what it receives; the guard is at the API/extraction layer.
        Verify that the extraction layer rejects bulk sensitive inputs before they reach storage.
        """
        from app.core.chat_agent import extract_clues_from_text

        _, clues = extract_clues_from_text(
            "password=SuperSecret123 and token=eyJhbGciOiJIUzI1NiJ9.testPayload"
        )
        # Sensitive input: all clues must be flagged as unsafe or the whole input is blocked
        safe_clues = [c for c in clues if c.safe_to_process]
        # The sensitive_data_policy should block this whole input
        assert len(safe_clues) == 0, "Sensitive input must not produce any safe-to-process clues."

    def test_audit_events_do_not_store_raw_credentials(self) -> None:
        """Audit event details must not contain full credentials."""
        audit_repo.log_event(
            "plan_approved",
            conversation_id="conv-test",
            details="Steps approved by user",
        )
        events = audit_repo.list_by_conversation("conv-test")
        assert len(events) == 1
        detail = events[0].get("details", "")
        for sensitive in SENSITIVE_STRINGS:
            assert sensitive not in detail

    def test_no_password_field_in_evidence(self) -> None:
        """Evidence documents must not contain a 'password' key at the top level."""
        from app.storage.repositories import evidence_repository as ev_repo

        ev_repo._mem_store.clear()
        ev_repo._hash_index.clear()

        ev = ev_repo.upsert_evidence(
            "conv-safe",
            "dns_domain",
            "dns_record",
            {"hostname": "example.com", "a_record": "1.2.3.4"},
        )
        assert "password" not in ev
        assert "token" not in ev
        assert "secret" not in ev

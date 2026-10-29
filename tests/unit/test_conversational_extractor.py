"""Unit tests for conversational clue extraction & normalization in chat_agent.py."""

from app.core.chat_agent import extract_clues_from_text


class TestConversationalExtraction:
    def test_extract_mixed_clues_from_natural_language(self) -> None:
        user_text = (
            "I am investigating a scam seller with Instagram username @fake_store_2026, "
            "phone: +1 202-555-0100, website: https://fake-store.xyz, and UPI handle merchant@paytm. "
            "Please check all public scam indicators."
        )

        objective, clues = extract_clues_from_text(user_text)

        assert "investigating a scam seller" in objective
        assert len(clues) >= 4

        clue_types = {c.type for c in clues}
        assert "username" in clue_types
        assert "phone" in clue_types
        assert "url" in clue_types or "domain" in clue_types
        assert "upi" in clue_types

        # Check normalization
        username_clue = next(c for c in clues if c.type == "username")
        assert username_clue.normalized_value == "fake_store_2026"

        phone_clue = next(c for c in clues if c.type == "phone")
        assert "+12025550100" in phone_clue.normalized_value

    def test_reject_sensitive_credentials_in_chat(self) -> None:
        text_with_pass = "Here is the login: victim@example.com:SuperSecretPassword123!"
        _, clues = extract_clues_from_text(text_with_pass)

        # Must flag sensitive material
        assert len(clues) == 1
        assert clues[0].sensitive is True
        assert clues[0].safe_to_process is False
        assert "[REDACTED" in clues[0].raw_value

    def test_crypto_address_extraction(self) -> None:
        text = "The scammer asked for Bitcoin: 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"
        _, clues = extract_clues_from_text(text)

        assert len(clues) >= 1
        crypto_clue = next(c for c in clues if c.type == "crypto_address")
        assert crypto_clue.normalized_value == "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"

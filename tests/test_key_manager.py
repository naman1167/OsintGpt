import time
import pytest
from unittest.mock import patch, MagicMock

from app.config import Settings
from app.core.key_manager import GeminiKeyManager, KeyHealth
from app.core.gemini_chat import (
    phone_specialist_brain,
    social_specialist_brain,
    orchestrator_chaining_brain,
)


def test_single_key_fallback():
    """Verify that when only GEMINI_API_KEY is provided, all vectors route to it."""
    with patch("app.core.key_manager.settings") as mock_settings:
        mock_settings.GEMINI_API_KEY = "single-default-key-123"
        mock_settings.GEMINI_KEY_PHONE = None
        mock_settings.GEMINI_KEY_SOCIAL = None
        mock_settings.GEMINI_KEY_ORCHESTRATOR = None
        mock_settings.GEMINI_KEY_CHAT = None
        mock_settings.GEMINI_API_KEYS = None

        km = GeminiKeyManager()
        assert km.get_key("phone") == "single-default-key-123"
        assert km.get_key("social") == "single-default-key-123"
        assert km.get_key("orchestrator") == "single-default-key-123"
        assert km.get_key("chat") == "single-default-key-123"


def test_dedicated_vector_routing():
    """Verify that dedicated keys route strictly to their corresponding purpose."""
    with patch("app.core.key_manager.settings") as mock_settings:
        mock_settings.GEMINI_API_KEY = "fallback-key"
        mock_settings.GEMINI_KEY_PHONE = "phone-key-456"
        mock_settings.GEMINI_KEY_SOCIAL = "social-key-789"
        mock_settings.GEMINI_KEY_ORCHESTRATOR = "orchestrator-key-012"
        mock_settings.GEMINI_KEY_CHAT = None
        mock_settings.GEMINI_API_KEYS = None

        km = GeminiKeyManager()
        assert km.get_key("phone") == "phone-key-456"
        assert km.get_key("social") == "social-key-789"
        assert km.get_key("orchestrator") == "orchestrator-key-012"
        assert km.get_key("chat") == "fallback-key"


def test_pool_round_robin():
    """Verify that GEMINI_API_KEYS pool distributes requests across keys."""
    with patch("app.core.key_manager.settings") as mock_settings:
        mock_settings.GEMINI_API_KEY = None
        mock_settings.GEMINI_KEY_PHONE = None
        mock_settings.GEMINI_KEY_SOCIAL = None
        mock_settings.GEMINI_KEY_ORCHESTRATOR = None
        mock_settings.GEMINI_KEY_CHAT = None
        mock_settings.GEMINI_API_KEYS = "keyA,keyB,keyC"

        km = GeminiKeyManager()
        keys_drawn = [km.get_key("chat") for _ in range(6)]
        assert keys_drawn == ["keyA", "keyB", "keyC", "keyA", "keyB", "keyC"]


def test_429_cooldown_and_failover():
    """Verify that when a dedicated key hits 429, it fails over to the next healthy key."""
    with patch("app.core.key_manager.settings") as mock_settings:
        mock_settings.GEMINI_API_KEY = "fallback-key"
        mock_settings.GEMINI_KEY_PHONE = "exhausted-phone-key"
        mock_settings.GEMINI_KEY_SOCIAL = None
        mock_settings.GEMINI_KEY_ORCHESTRATOR = None
        mock_settings.GEMINI_KEY_CHAT = None
        mock_settings.GEMINI_API_KEYS = "pool-key-1,pool-key-2"

        km = GeminiKeyManager()
        assert km.get_key("phone") == "exhausted-phone-key"

        # Mark 429 exhaustion on the dedicated phone key
        km.mark_exhausted("exhausted-phone-key", cooldown_seconds=60.0)

        # Immediate next request for 'phone' must bypass the cooling key and pick from pool/fallback
        next_key = km.get_key("phone")
        assert next_key != "exhausted-phone-key"
        assert next_key in ["fallback-key", "pool-key-1", "pool-key-2"]

        status = km.get_status()
        assert status["cooldown_keys"] == 1
        assert status["healthy_keys"] == 3


def test_all_keys_in_cooldown_graceful_handling():
    """Verify that if all keys are on cooldown, system returns the earliest available key without crash."""
    with patch("app.core.key_manager.settings") as mock_settings:
        mock_settings.GEMINI_API_KEY = "key1"
        mock_settings.GEMINI_KEY_PHONE = None
        mock_settings.GEMINI_KEY_SOCIAL = None
        mock_settings.GEMINI_KEY_ORCHESTRATOR = None
        mock_settings.GEMINI_KEY_CHAT = None
        mock_settings.GEMINI_API_KEYS = "key2"

        km = GeminiKeyManager()
        km.mark_exhausted("key1", cooldown_seconds=10.0)
        km.mark_exhausted("key2", cooldown_seconds=20.0)

        # Both keys cooling down, must pick key1 (shorter remaining cooldown)
        best_available = km.get_key("chat")
        assert best_available == "key1"


@pytest.mark.asyncio
async def test_sub_brains_call_with_correct_purposes():
    """Verify that phone, social, and orchestrator sub-brains invoke LLM with proper purpose routing."""
    with patch("app.core.gemini_chat.generate_gemini_chat_response") as mock_chat:
        mock_chat.return_value = "Mocked factual analysis"

        # 1. Phone brain
        res_phone = await phone_specialist_brain(
            phone_number="+91 9968874212",
            evidence_digest="Carrier: Airtel Delhi, WhatsApp: Active",
        )
        assert res_phone == "Mocked factual analysis"
        mock_chat.assert_called_with(
            user_message=pytest.approx(mock_chat.call_args[1]["user_message"]),
            purpose="phone",
            temperature=0.1,
            system_instruction=pytest.approx(mock_chat.call_args[1]["system_instruction"]),
            timeout_seconds=12.0,
        )

        # 2. Social brain
        res_social = await social_specialist_brain(
            handle="testuser",
            evidence_digest="Bio: OSINT enthusiast, Location: New Delhi",
            platform="instagram",
        )
        assert res_social == "Mocked factual analysis"
        assert mock_chat.call_args[1]["purpose"] == "social"
        assert mock_chat.call_args[1]["temperature"] == 0.2

        # 3. Orchestrator brain
        res_orch = await orchestrator_chaining_brain(
            evidence_digest="Observed 3 linked handles across Instagram and GitHub",
        )
        assert res_orch == "Mocked factual analysis"
        assert mock_chat.call_args[1]["purpose"] == "orchestrator"
        assert mock_chat.call_args[1]["temperature"] == 0.1

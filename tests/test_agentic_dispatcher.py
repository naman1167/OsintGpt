import json
import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.db import SessionLocal
from app.core.gemini_tools import (
    get_agentic_function_declarations,
    execute_agentic_tool,
)
from app.core.agentic_dispatcher import (
    execute_agentic_turn,
    _extract_clues_from_tool_output,
)


class TestAgenticDeclarations:
    def test_function_declarations_schema(self):
        decls = get_agentic_function_declarations()
        assert len(decls) >= 8
        names = [d["name"] for d in decls]
        assert "inspect_instagram_account" in names
        assert "lookup_social_profiles" in names
        assert "analyze_profile_bio" in names
        assert "verify_email_registrations" in names
        assert "trace_phone_number" in names
        assert "run_reverse_image_search" in names
        assert "lookup_upi_id" in names
        assert "investigate_domain" in names
        assert "execute_targeted_dork" in names

        for d in decls:
            assert "name" in d
            assert "description" in d
            assert "parameters" in d
            assert d["parameters"]["type"] == "OBJECT"
            assert "properties" in d["parameters"]


class TestAgenticToolExecutor:
    @pytest.mark.asyncio
    async def test_lookup_upi_id(self):
        res = await execute_agentic_tool("lookup_upi_id", {"upi_id": "testuser@okhdfc"})
        assert res["status"] == "success"
        assert res["handle"] == "testuser"
        assert res["psp_suffix"] == "okhdfc"
        assert "HDFC Bank" in res["bank_app"]

    @pytest.mark.asyncio
    async def test_trace_phone_number(self):
        with patch("app.tools.adapters.phoneinfoga_adapter.PhoneInfogaAdapter.execute", AsyncMock()) as mock_exec:
            mock_out = MagicMock()
            mock_out.status = "found"
            mock_out.raw_payload = {"carrier": "Airtel", "circle": "Delhi", "e164": "+919876543210"}
            mock_exec.return_value = mock_out

            res = await execute_agentic_tool("trace_phone_number", {"phone_number": "+91 9876543210"})
            assert res["status"] in ("found", "success")
            assert res["carrier"] == "Airtel"
            assert res["circle"] == "Delhi"
            assert "wa.me/919876543210" in res["whatsapp_endpoint"]

    @pytest.mark.asyncio
    async def test_inspect_instagram_account(self):
        with patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter.execute_action", AsyncMock()) as mock_act:
            mock_act.return_value = {"status": "success", "markdown": "Instagram Bio for @nasa"}
            res = await execute_agentic_tool("inspect_instagram_account", {"username": "nasa", "action": "info"})
            assert res["status"] == "success"
            assert res["username"] == "nasa"
            assert res["action"] == "info"

    def test_extract_clues_from_tool_output(self):
        # 1. Instagram markdown with email and telegram
        ig_res = {
            "output": {
                "markdown": "Bio: Contact us at ops@nasa.gov or TG: t.me/nasa_official"
            }
        }
        clues = _extract_clues_from_tool_output("inspect_instagram_account", ig_res)
        emails = [c["value"] for c in clues if c["type"] == "email"]
        usernames = [c["value"] for c in clues if c["type"] == "username"]
        assert "ops@nasa.gov" in emails
        assert "nasa_official" in usernames


class TestAgenticDispatcherLoop:
    def setup_method(self):
        self.client = TestClient(app)
        self.db = SessionLocal()

    def teardown_method(self):
        self.db.close()

    @pytest.mark.asyncio
    async def test_casual_chat_zero_tools_called(self):
        # 1. Create a conversation
        init_res = self.client.post("/api/chat/conversations", json={"initial_message": "hi"})
        assert init_res.status_code == 200
        cid = init_res.json()["conversation_id"]

        # 2. Mock Gemini to return direct text (no functionCall)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {"content": {"parts": [{"text": "Haan bhai! Main Argus hoon, kya help chahiye?"}]}}
            ]
        }

        with patch("httpx.AsyncClient.post", AsyncMock(return_value=mock_resp)):
            result = await execute_agentic_turn(cid, "Kaise ho bhai?", db=self.db)
            assert result["phase"] == "done"
            assert "Argus" in result["message"] or "OsintGpt" in result["message"]
            assert len(result["activity"]) == 0  # No tools called

    @pytest.mark.asyncio
    async def test_targeted_tool_invocation(self):
        init_res = self.client.post("/api/chat/conversations", json={"initial_message": "Investigate"})
        cid = init_res.json()["conversation_id"]

        # Mock turn 1: Gemini calls inspect_instagram_account
        turn1_resp = MagicMock()
        turn1_resp.status_code = 200
        turn1_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "functionCall": {
                                    "name": "inspect_instagram_account",
                                    "args": {"username": "testuser", "action": "info"},
                                    "id": "call_123"
                                }
                            }
                        ]
                    }
                }
            ]
        }

        # Mock turn 2: Gemini synthesizes final response after receiving tool output
        turn2_resp = MagicMock()
        turn2_resp.status_code = 200
        turn2_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "Profile @testuser found on Instagram with 10k followers."}
                        ]
                    }
                }
            ]
        }

        with patch("httpx.AsyncClient.post", AsyncMock(side_effect=[turn1_resp, turn2_resp])), \
             patch("app.core.agentic_dispatcher.execute_agentic_tool", AsyncMock(return_value={"status": "success", "username": "testuser"})):
            
            result = await execute_agentic_turn(cid, "Bhai sirf @testuser ka instagram bio check karo", db=self.db)
            assert result["phase"] == "done"
            assert "Profile @testuser" in result["message"]
            assert len(result["activity"]) > 0  # Tool was called!
            assert any("inspect_instagram_account" in a["step"] for a in result["activity"])

    def test_chat_messages_endpoint_uses_agentic_dispatcher(self):
        # Test that POST /api/chat/conversations/{id}/messages runs cleanly
        init_res = self.client.post("/api/chat/conversations", json={"initial_message": "New case"})
        assert init_res.status_code == 200
        cid = init_res.json()["conversation_id"]

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {"content": {"parts": [{"text": "Agentic reply from Gemini."}]}}
            ]
        }

        with patch("httpx.AsyncClient.post", AsyncMock(return_value=mock_resp)):
            msg_res = self.client.post(
                f"/api/chat/conversations/{cid}/messages",
                json={"content": "What is the capital of France?"}
            )
            assert msg_res.status_code == 200
            data = msg_res.json()
            assert data["phase"] == "done"
            assert "Agentic reply" in data["message"]

    @pytest.mark.asyncio
    async def test_instagram_scope_isolation_and_avatar_forensics(self):
        init_res = self.client.post("/api/chat/conversations", json={"initial_message": "New case"})
        cid = init_res.json()["conversation_id"]

        # Mock turn: Gemini calls inspect_instagram_account and returns text with cross-platform suggestion
        turn1_resp = MagicMock()
        turn1_resp.status_code = 200
        turn1_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "functionCall": {
                                    "name": "inspect_instagram_account",
                                    "args": {"username": "testuser", "action": "info"},
                                    "id": "call_abc"
                                }
                            }
                        ]
                    }
                }
            ]
        }

        turn2_resp = MagicMock()
        turn2_resp.status_code = 200
        turn2_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "Profile @testuser scanned on Instagram.\n\nBhai, kya main iska username baaki platforms par check karun?"}
                        ]
                    }
                }
            ]
        }

        mock_tool_output = {
            "status": "success",
            "username": "testuser",
            "profile_pic_url": "https://example.com/avatar.jpg",
            "output": {
                "command": "info",
                "status": "success",
                "data": {"bio": "veni vidi vici", "profile_pic_url": "https://example.com/avatar.jpg"}
            }
        }

        with patch("httpx.AsyncClient.post", AsyncMock(side_effect=[turn1_resp, turn2_resp])), \
             patch("app.core.agentic_dispatcher.execute_agentic_tool", AsyncMock(return_value=mock_tool_output)), \
             patch("app.core.vision_forensics.inspect_media_target", AsyncMock(return_value={"image_url": "https://example.com/avatar.jpg", "exif": {}, "reverse_search": {"google_lens": "https://lens.google.com"}})):

            prompt = "bhai yeh le instagram username testuser avatar image ka analysis kar aur interest nikal"
            res = await execute_agentic_turn(cid, prompt, db=self.db)

            # 1. Scope Isolation: cross-platform suggestion must be stripped
            assert "baaki platforms par check karun" not in res["message"]
            assert "Profile @testuser scanned" in res["message"]

            # 2. Autonomous Avatar Forensics: media_forensics must be populated
            assert res["media_forensics"] is not None
            assert res["media_forensics"]["image_url"] == "https://example.com/avatar.jpg"

            # 3. Strictly Instagram-focused followups
            for f in res["suggested_followups"]:
                assert "social networks" not in f.lower()

    def test_direct_routing_bypasses_plan_for_conversational_prompts(self):
        # A conversational prompt with keywords like 'instagram', 'avatar', 'interest'
        prompt = "bhaii yeh le instagram username testuser iska following se interest nikal and avatar image ka analysis kar"

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {"content": {"parts": [{"text": "Dossier complete for @testuser."}]}}
            ]
        }

        with patch("httpx.AsyncClient.post", AsyncMock(return_value=mock_resp)), \
             patch("app.core.agentic_dispatcher.execute_agentic_tool", AsyncMock(return_value={"status": "success", "username": "testuser"})):

            res = self.client.post("/api/chat/conversations", json={"initial_message": prompt})
            assert res.status_code == 200
            data = res.json()
            # Must NOT be gated behind an approval plan
            assert data["phase"] == "done"
            assert data.get("plan") is None
            assert "Dossier complete" in data["message"]

    @pytest.mark.asyncio
    async def test_instagram_highlights_reverse_search_and_following_interests(self):
        init_res = self.client.post("/api/chat/conversations", json={"initial_message": "New case"})
        cid = init_res.json()["conversation_id"]

        turn1_resp = MagicMock()
        turn1_resp.status_code = 200
        turn1_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "functionCall": {
                                    "name": "inspect_instagram_account",
                                    "args": {"username": "sample_investigation_target", "action": "info"},
                                    "id": "call_inspect_1"
                                }
                            }
                        ]
                    }
                }
            ]
        }

        turn2_resp = MagicMock()
        turn2_resp.status_code = 200
        turn2_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "Reconnaissance completed for @sample_investigation_target. Inferred interests and highlights extracted."}
                        ]
                    }
                }
            ]
        }

        mock_inspect_output = {
            "status": "success",
            "username": "sample_investigation_target",
            "profile_pic_url": "https://example.com/avatar.jpg",
            "output": {
                "command": "info",
                "status": "success",
                "data": {
                    "bio": "veni, vidi, vici ✨",
                    "following_count": 504,
                    "follower_count": 153,
                    "profile_pic_url": "https://example.com/avatar.jpg",
                }
            }
        }

        mock_hl_output = {
            "status": "success",
            "username": "sample_investigation_target",
            "total_highlights": 1,
            "highlights": [
                {
                    "title": "🇸🇬",
                    "cover_url": "https://example.com/sg_cover.jpg",
                    "media_count": 5,
                    "categories": ["✈️ Travel / Adventure"],
                    "reverse_search": {
                        "google_lens": "https://lens.google.com/uploadbyurl?url=https%3A%2F%2Fexample.com%2Fsg_cover.jpg",
                        "yandex_images": "https://yandex.com/images/search?rpt=imageview&url=https%3A%2F%2Fexample.com%2Fsg_cover.jpg",
                        "bing_visual": "https://www.bing.com/images/searchbyimage?cbir=sbi&imgurl=https%3A%2F%2Fexample.com%2Fsg_cover.jpg",
                        "tineye": "https://tineye.com/search?url=https%3A%2F%2Fexample.com%2Fsg_cover.jpg",
                    }
                }
            ],
            "inferred_interests": ["✈️ Travel / Adventure"],
            "markdown": "Story Highlights Markdown",
        }

        with patch("httpx.AsyncClient.post", AsyncMock(side_effect=[turn1_resp, turn2_resp])), \
             patch("app.core.agentic_dispatcher.execute_agentic_tool", AsyncMock(return_value=mock_inspect_output)), \
             patch("app.core.instagram_highlights_extractor.fetch_story_highlights", AsyncMock(return_value=mock_hl_output)), \
             patch("app.core.vision_forensics.inspect_media_target", AsyncMock(return_value={"image_url": "https://example.com/avatar.jpg", "exif": {}, "reverse_search": {"google_lens": "https://lens.google.com"}})):

            prompt = "bhaii i need ki hightlishts dekh ke image ka osint karreee and ha ik ik post ka bhiii and following se interst ka pata lage target sample_investigation_target"
            res = await execute_agentic_turn(cid, prompt, db=self.db)

            # 1. Highlights payload must have 1-click reverse search links
            assert res["highlights"] is not None
            assert res["highlights"]["total_highlights"] == 1
            hl = res["highlights"]["highlights"][0]
            assert "reverse_search" in hl
            assert "lens.google.com" in hl["reverse_search"]["google_lens"]
            assert "yandex.com/images" in hl["reverse_search"]["yandex_images"]
            assert "bing.com/images" in hl["reverse_search"]["bing_visual"]
            assert "tineye.com" in hl["reverse_search"]["tineye"]

            # 2. Interest profile must be populated from following count (504), bio, and highlights
            assert res["interest_profile"] is not None
            interests = res["interest_profile"]["interests"]
            assert any("Philosophy" in i for i in interests)
            assert any("Travel" in i for i in interests)
            assert any("Active Content & Community Consumer" in i for i in interests)

    def test_in_chat_session_configuration_and_following_extraction(self):
        # 1. Create a conversation without calling live LLM
        init_res = self.client.post("/api/chat/conversations", json={"initial_message": "New case"})
        cid = init_res.json()["conversation_id"]

        from app.api.chat import _ACTIVE_CONVERSATIONS
        from app.core.chat_agent import ExtractedClue
        state = _ACTIVE_CONVERSATIONS[cid]
        state.extracted_clues.append(ExtractedClue(type="username", raw_value="target_user", normalized_value="target_user", platform="instagram"))

        # 2. Send session token in chat
        session_cookie = "123456789%3Atest_session_string%3A99"
        mock_graph = {
            "status": "success",
            "accounts": [
                {"username": "cbum", "full_name": "Chris Bumstead", "follower_count": 25000000},
                {"username": "samaltman", "full_name": "Sam Altman", "follower_count": 3000000},
            ],
            "count": 2,
            "markdown": "Found 2 accounts",
        }

        with patch("app.core.instagram_session_manager.validate_instagram_session", AsyncMock(return_value={"valid": True, "status": "authenticated"})), \
             patch("app.core.instagram_session_manager.save_instagram_session_to_env", return_value=True), \
             patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter.execute_action", AsyncMock(return_value=mock_graph)):

            msg_res = self.client.post(f"/api/chat/conversations/{cid}/messages", json={"content": f"set session {session_cookie}"})
            assert msg_res.status_code == 200
            data = msg_res.json()
            assert data["phase"] == "done"
            assert "Instagram Session Connected" in data["message"]
            assert data.get("interest_profile") is not None
            interests = data["interest_profile"]["interests"]
            assert any("Fitness" in i for i in interests)
            assert any("Tech" in i for i in interests)

    def test_pasted_following_handles_generates_interest_profile(self):
        init_res = self.client.post("/api/chat/conversations", json={"initial_message": "New case"})
        cid = init_res.json()["conversation_id"]

        from app.api.chat import _ACTIVE_CONVERSATIONS
        from app.core.chat_agent import ExtractedClue
        state = _ACTIVE_CONVERSATIONS[cid]
        state.extracted_clues.append(ExtractedClue(type="username", raw_value="namansethiiii", normalized_value="namansethiiii", platform="instagram"))

        pasted_prompt = "following: @virat.kohli, @cbum, @samaltman, @arijitsingh, @ferrari"
        msg_res = self.client.post(f"/api/chat/conversations/{cid}/messages", json={"content": pasted_prompt})
        assert msg_res.status_code == 200
        data = msg_res.json()
        assert data["phase"] == "done"
        assert "Following-Derived Interest Intelligence" in data["message"]
        assert data.get("social_graph") is not None
        assert data.get("interest_profile") is not None
        interests = data["interest_profile"]["interests"]
        assert any("Cricket" in i or "Sports" in i for i in interests)
        assert any("Fitness" in i for i in interests)
        assert any("Tech" in i for i in interests)
        assert any("Music" in i for i in interests)

    def test_set_instagram_session_api_endpoint(self):
        init_res = self.client.post("/api/chat/conversations", json={"initial_message": "New case"})
        cid = init_res.json()["conversation_id"]

        from app.api.chat import _ACTIVE_CONVERSATIONS
        from app.core.chat_agent import ExtractedClue
        state = _ACTIVE_CONVERSATIONS[cid]
        state.extracted_clues.append(ExtractedClue(type="username", raw_value="namansethiiii", normalized_value="namansethiiii", platform="instagram"))

        with patch("app.core.instagram_session_manager.validate_instagram_session", AsyncMock(return_value={"valid": True, "status": "authenticated"})), \
             patch("app.core.instagram_session_manager.save_instagram_session_to_env", return_value=True), \
             patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter.execute_action", AsyncMock(return_value={"status": "success", "accounts": [], "count": 0})):

            res = self.client.post("/api/chat/set-instagram-session", json={
                "session_id": "123456789%3Amockcookie%3A12",
                "conversation_id": cid,
            })
            assert res.status_code == 200
            data = res.json()
            assert data["status"] == "success"
            assert "validation" in data

"""
Tests: Instagram Social Graph Intelligence
  - celebrity_detector.py
  - interest_profiler.py (rule-based path, Gemini mocked)
  - New gemini_tools entries: get_instagram_social_graph, infer_instagram_interests
  - OsintgramAdapter.execute_action followings/followers (mocked HTTP)
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ─────────────────────────────────────────────────────────────────
# 1. Celebrity Detector Tests
# ─────────────────────────────────────────────────────────────────

class TestCelebrityDetector:
    def test_mega_celebrity_by_follower_count(self):
        from app.core.celebrity_detector import classify_following_list
        accounts = [
            {"username": "somestar", "follower_count": 25_000_000, "is_verified": True},
        ]
        result = classify_following_list(accounts)
        assert result["total"] == 1
        celebs = result["celebrities"]
        assert len(celebs) == 1
        assert celebs[0]["tier"] == "mega_celebrity"

    def test_known_celebrity_handle_no_count(self):
        from app.core.celebrity_detector import classify_following_list
        accounts = [
            {"username": "cristiano", "follower_count": None, "is_verified": False},
        ]
        result = classify_following_list(accounts)
        assert any(c["tier"] in ("celebrity", "mega_celebrity") for c in result["celebrities"])

    def test_brand_classification(self):
        from app.core.celebrity_detector import classify_following_list
        accounts = [
            {"username": "nike", "follower_count": 300_000, "is_verified": True},
            {"username": "adidas", "follower_count": 200_000, "is_verified": True},
        ]
        result = classify_following_list(accounts)
        assert len(result["brands"]) == 2

    def test_regular_account(self):
        from app.core.celebrity_detector import classify_following_list
        accounts = [
            {"username": "myfriend123", "follower_count": 150, "is_verified": False},
        ]
        result = classify_following_list(accounts)
        assert len(result["regular"]) == 1
        assert result["celebrities"] == []

    def test_mixed_list(self):
        from app.core.celebrity_detector import classify_following_list
        accounts = [
            {"username": "virat.kohli", "follower_count": 260_000_000, "is_verified": True},
            {"username": "nike", "follower_count": 10_000_000, "is_verified": True},
            {"username": "localuser", "follower_count": 500, "is_verified": False},
            {"username": "smallinfluencer", "follower_count": 25_000, "is_verified": False},
        ]
        result = classify_following_list(accounts)
        assert result["total"] == 4
        assert len(result["celebrities"]) >= 1
        assert len(result["brands"]) >= 1
        # At least one regular/micro
        assert len(result["regular"]) + len(result["micro_influencers"]) >= 1

    def test_summary_md_contains_celebrity(self):
        from app.core.celebrity_detector import classify_following_list
        accounts = [{"username": "selenagomez", "follower_count": 400_000_000, "is_verified": True}]
        result = classify_following_list(accounts)
        assert "selenagomez" in result["summary_md"]


# ─────────────────────────────────────────────────────────────────
# 2. Interest Profiler Tests (Gemini mocked)
# ─────────────────────────────────────────────────────────────────

class TestInterestProfiler:
    @pytest.mark.asyncio
    async def test_rule_based_tech_interest(self):
        from app.core.interest_profiler import build_interest_profile
        with patch("app.core.interest_profiler._gemini_synthesise", new=AsyncMock(return_value=None)):
            profile = await build_interest_profile(
                username="testuser",
                bio="Python developer | AI enthusiast | hackathon lover",
                following_list=[],
                recent_captions=["Just shipped a new Python library!", "Loving the new Gemini API"],
                hashtags=["#python", "#ai", "#coding"],
            )
        assert any("Tech" in i or "Gaming" in i for i in profile["interests"])
        assert profile["username"] == "testuser"
        assert profile["confidence"] in ("low", "medium", "high")
        assert "markdown" in profile

    @pytest.mark.asyncio
    async def test_celebrity_connection_in_following(self):
        from app.core.interest_profiler import build_interest_profile
        following = [
            {"username": "virat.kohli", "follower_count": 260_000_000, "is_verified": True},
            {"username": "bhuvan.bam22", "follower_count": 15_000_000, "is_verified": False},
        ]
        with patch("app.core.interest_profiler._gemini_synthesise", new=AsyncMock(return_value="This user is interested in cricket and comedy.")):
            profile = await build_interest_profile(
                username="fan_user",
                bio="Big cricket fan",
                following_list=following,
            )
        assert profile["celebrity_connections"] >= 1
        assert profile["ai_summary"] is not None
        assert "Cricket" in "\n".join(profile["interests"]) or profile["celebrity_connections"] >= 1

    @pytest.mark.asyncio
    async def test_empty_profile_returns_low_confidence(self):
        from app.core.interest_profiler import build_interest_profile
        with patch("app.core.interest_profiler._gemini_synthesise", new=AsyncMock(return_value=None)):
            profile = await build_interest_profile(username="ghost_user")
        assert profile["confidence"] == "low"
        assert profile["celebrity_connections"] == 0

    @pytest.mark.asyncio
    async def test_markdown_contains_username(self):
        from app.core.interest_profiler import build_interest_profile
        with patch("app.core.interest_profiler._gemini_synthesise", new=AsyncMock(return_value=None)):
            profile = await build_interest_profile(username="realuser", bio="Traveller and foodie")
        assert "realuser" in profile["markdown"]

    @pytest.mark.asyncio
    async def test_following_count_and_bio_and_highlights_profiling(self):
        from app.core.interest_profiler import build_interest_profile
        with patch("app.core.interest_profiler._gemini_synthesise", new=AsyncMock(return_value=None)):
            profile = await build_interest_profile(
                username="sample_investigation_target",
                bio="veni, vidi, vici ✨",
                following_list=[],
                highlights_titles=["🇸🇬"],
                following_count=504,
                follower_count=153,
            )
        # Verify philosophy / latin quote recognition
        assert any("Philosophy" in i for i in profile["interests"])
        # Verify highlight title recognition (Singapore emoji)
        assert any("Travel" in i for i in profile["interests"])
        # Verify high following ratio recognition (504 following)
        assert any("Active Content & Community Consumer" in i for i in profile["interests"])
        # Verify both keys present for backward & forward frontend compatibility
        assert "top_interests" in profile
        assert profile["top_interests"] == profile["interests"]


# ─────────────────────────────────────────────────────────────────
# 3. OsintgramAdapter Social Graph Tests
# ─────────────────────────────────────────────────────────────────

class TestOsintgramSocialGraph:
    @pytest.mark.asyncio
    async def test_followings_returns_accounts_from_hikerapi(self):
        from app.tools.adapters.osintgram_adapter import OsintgramAdapter

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "users": [
                {"username": "nasa", "full_name": "NASA", "follower_count": 90_000_000, "is_verified": True},
                {"username": "spacex", "full_name": "SpaceX", "follower_count": 10_000_000, "is_verified": True},
            ]
        }

        with patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter._fetch_hikerapi_user", new=AsyncMock(return_value=None)), \
             patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter._fetch_public_web_info", new=AsyncMock(return_value={"status_code": 200, "followers_str": "5000", "following_str": "200"})), \
             patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client_cls.return_value = mock_client

            import os
            os.environ["OSINTGRAM_HIKERAPI_TOKEN"] = "test_token_123"
            adapter = OsintgramAdapter()
            result = await adapter.execute_action("testuser", "followings")
            os.environ.pop("OSINTGRAM_HIKERAPI_TOKEN", None)

        assert result["command"] == "followings"
        assert result["status"] in ("success", "partial")
        assert "markdown" in result

    @pytest.mark.asyncio
    async def test_followings_partial_fallback_no_token(self):
        from app.tools.adapters.osintgram_adapter import OsintgramAdapter
        import os
        os.environ.pop("OSINTGRAM_HIKERAPI_TOKEN", None)

        # Mock both fetches to return count-only data
        with patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter._fetch_hikerapi_user", new=AsyncMock(return_value=None)), \
             patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter._fetch_public_web_info", new=AsyncMock(return_value={"status_code": 200, "followers_str": "5000", "following_str": "200"})), \
             patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_response = MagicMock()
            mock_response.status_code = 400
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client_cls.return_value = mock_client

            adapter = OsintgramAdapter()
            result = await adapter.execute_action("testuser", "followings")

        assert result["command"] == "followings"
        assert result["status"] in ("success", "partial")
        assert "markdown" in result

    @pytest.mark.asyncio
    async def test_followers_command(self):
        from app.tools.adapters.osintgram_adapter import OsintgramAdapter
        with patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter._fetch_hikerapi_user", new=AsyncMock(return_value=None)), \
             patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter._fetch_public_web_info", new=AsyncMock(return_value={"status_code": 200, "followers_str": "12000", "following_str": "300"})), \
             patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_response = MagicMock()
            mock_response.status_code = 400
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client_cls.return_value = mock_client

            adapter = OsintgramAdapter()
            result = await adapter.execute_action("testuser", "followers")

        assert result["command"] == "followers"
        assert "markdown" in result


# ─────────────────────────────────────────────────────────────────
# 4. Gemini Tool Declarations — New Tools Present
# ─────────────────────────────────────────────────────────────────

class TestNewGeminiToolDeclarations:
    def test_get_instagram_social_graph_declared(self):
        from app.core.gemini_tools import get_agentic_function_declarations
        decls = get_agentic_function_declarations()
        names = [d["name"] for d in decls]
        assert "get_instagram_social_graph" in names

    def test_infer_instagram_interests_declared(self):
        from app.core.gemini_tools import get_agentic_function_declarations
        decls = get_agentic_function_declarations()
        names = [d["name"] for d in decls]
        assert "infer_instagram_interests" in names

    def test_get_instagram_social_graph_schema(self):
        from app.core.gemini_tools import get_agentic_function_declarations
        decls = get_agentic_function_declarations()
        decl = next(d for d in decls if d["name"] == "get_instagram_social_graph")
        props = decl["parameters"]["properties"]
        assert "username" in props
        assert "action" in props
        assert props["action"]["enum"] == ["followings", "followers"]
        assert "username" in decl["parameters"]["required"]

    def test_total_tool_count(self):
        from app.core.gemini_tools import get_agentic_function_declarations
        decls = get_agentic_function_declarations()
        # Original tools + social graph + interest profiler + engagement tool
        assert len(decls) >= 11


# ─────────────────────────────────────────────────────────────────
# 5. execute_agentic_tool — dispatcher for new tools
# ─────────────────────────────────────────────────────────────────

class TestAgenticToolDispatcherNewTools:
    @pytest.mark.asyncio
    async def test_get_instagram_social_graph_dispatches(self):
        from app.core.gemini_tools import execute_agentic_tool

        mock_graph_result = {
            "command": "followings", "status": "success",
            "accounts": [
                {"username": "cristiano", "follower_count": 600_000_000, "is_verified": True, "full_name": "CR7"},
            ],
            "count": 1,
            "markdown": "### followings",
            "source": "hikerapi",
        }

        with patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter.execute_action", new=AsyncMock(return_value=mock_graph_result)):
            result = await execute_agentic_tool(
                "get_instagram_social_graph",
                {"username": "testuser", "action": "followings", "detect_celebrities": True}
            )

        assert result["tool"] == "get_instagram_social_graph"
        assert result["status"] in ("success", "partial")
        assert "celebrity_classification" in result
        assert result["celebrity_classification"]["total"] == 1

    @pytest.mark.asyncio
    async def test_infer_instagram_interests_dispatches(self):
        from app.core.gemini_tools import execute_agentic_tool

        with patch("app.core.interest_profiler._gemini_synthesise", new=AsyncMock(return_value="Loves cricket and music.")):
            result = await execute_agentic_tool(
                "infer_instagram_interests",
                {
                    "username": "fanuser",
                    "bio_text": "Cricket lover. Music is life.",
                    "following_list": ["virat.kohli", "arijitsingh"],
                    "recent_captions": ["Watching IPL tonight!"],
                    "hashtags": ["#cricket", "#ipl"],
                }
            )

        assert result["tool"] == "infer_instagram_interests"
        assert result["status"] == "success"
        assert "interests" in result
        assert "ai_summary" in result
        assert result["ai_summary"] == "Loves cricket and music."

    def test_category_distribution_in_celebrity_detector(self):
        from app.core.celebrity_detector import classify_following_list
        accounts = [
            {"username": "cbum", "full_name": "Chris Bumstead"},
            {"username": "samaltman", "full_name": "Sam Altman"},
            {"username": "virat.kohli", "full_name": "Virat Kohli"},
            {"username": "arijitsingh", "full_name": "Arijit Singh"},
            {"username": "ferrari", "full_name": "Ferrari"},
            {"username": "local_gym_coach", "full_name": "Delhi Fitness Trainer"},
        ]
        result = classify_following_list(accounts)
        cat_dist = result["category_distribution"]
        assert "💪 Fitness / Health" in cat_dist
        assert cat_dist["💪 Fitness / Health"] >= 2  # cbum + local_gym_coach
        assert "💻 Tech / Gaming" in cat_dist
        assert "🏏 Cricket / Sports" in cat_dist
        assert "🎵 Music" in cat_dist
        assert "🏎️ Automobiles / Racing" in cat_dist
        assert len(result["top_categories"]) >= 3

    def test_session_manager_text_extraction(self):
        from app.core.instagram_session_manager import (
            extract_session_from_text,
            extract_pasted_following_handles,
        )
        assert extract_session_from_text("set session 123456789%3AabcXYZ_123%3A12") == "123456789%3AabcXYZ_123%3A12"
        assert extract_session_from_text("session: 987654321%3AmnoPQR_456%3A99") == "987654321%3AmnoPQR_456%3A99"
        assert extract_session_from_text("hey bro check this") is None

        # Handle extraction from pasted list
        pasted = "following: @virat.kohli, @nike, @samaltman, @cristiano"
        handles = extract_pasted_following_handles(pasted)
        assert "virat.kohli" in handles
        assert "nike" in handles
        assert "samaltman" in handles
        assert "cristiano" in handles
        assert len(handles) == 4

    @pytest.mark.asyncio
    async def test_authenticated_session_multi_page_following_pagination(self):
        from app.tools.adapters.osintgram_adapter import OsintgramAdapter

        p1_resp = MagicMock()
        p1_resp.status_code = 200
        p1_resp.json.return_value = {
            "users": [
                {"username": "user1", "full_name": "User One", "follower_count": 1000},
                {"username": "user2", "full_name": "User Two", "follower_count": 2000},
            ],
            "next_max_id": "page_2_token",
        }

        p2_resp = MagicMock()
        p2_resp.status_code = 200
        p2_resp.json.return_value = {
            "users": [
                {"username": "user3", "full_name": "User Three", "follower_count": 3000},
            ],
            "next_max_id": None,
        }

        with patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter._fetch_hikerapi_user", new=AsyncMock(return_value=None)), \
             patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter._fetch_public_web_info", new=AsyncMock(return_value={"status_code": 200, "followers_str": "100", "following_str": "3"})), \
             patch("app.config.settings.INSTAGRAM_SESSION_ID", "mock_session_token_123"), \
             patch("httpx.AsyncClient") as mock_client_cls:

            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=None)
            mock_client.get = AsyncMock(side_effect=[p1_resp, p2_resp])
            mock_client_cls.return_value = mock_client

            with patch("instaloader.Profile.from_username") as mock_profile:
                mock_p = MagicMock()
                mock_p.userid = 12345
                mock_profile.return_value = mock_p

                adapter = OsintgramAdapter()
                res = await adapter.execute_action("targetuser", "followings")

            assert res["status"] == "success"
            assert res["count"] == 3
            assert len(res["accounts"]) == 3
            unames = [a["username"] for a in res["accounts"]]
            assert "user1" in unames
            assert "user2" in unames
            assert "user3" in unames

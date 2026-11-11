"""
Tests: Instagram Engagement Intelligence
  - app/core/engagement_analyzer.py: analyze_tagged_posts, analyze_comments_activity, analyze_likes_metrics
  - app/tools/adapters/osintgram_adapter.py: execute_action("engagement")
  - app/core/interest_profiler.py: tagged events and comments integration
  - app/core/gemini_tools.py: get_instagram_engagement tool declaration & dispatcher
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ─────────────────────────────────────────────────────────────────
# 1. Engagement Analyzer Unit Tests
# ─────────────────────────────────────────────────────────────────

class TestEngagementAnalyzer:
    def test_analyze_tagged_posts_detects_events_and_collaborators(self):
        from app.core.engagement_analyzer import analyze_tagged_posts

        posts = [
            {"author": "friend1", "caption": "Great time at the AI hackathon today! #coding", "location": "Bangalore"},
            {"author": "friend1", "caption": "Attending the tech conference with the squad", "location": "Mumbai"},
            {"author": "colleague_bob", "caption": "Wedding reception night!", "location": "Delhi"},
            {"author": "target_user", "caption": "My own caption should not count as tagger", "location": ""},
        ]
        res = analyze_tagged_posts(posts, target_username="target_user")

        assert res["total_tagged_posts"] == 4
        # friend1 has 2 tags, colleague_bob has 1
        collabs = {c["username"]: c["tag_count"] for c in res["frequent_collaborators"]}
        assert collabs["friend1"] == 2
        assert collabs["colleague_bob"] == 1
        assert "target_user" not in collabs

        # Events detected
        assert any("Hackathon" in ev for ev in res["detected_events"])
        assert any("Conference" in ev for ev in res["detected_events"])
        assert any("Wedding" in ev for ev in res["detected_events"])

        # Locations
        assert "Bangalore" in res["locations"]
        assert "Mumbai" in res["locations"]

    def test_analyze_comments_activity_identifies_inner_circle(self):
        from app.core.engagement_analyzer import analyze_comments_activity

        comments = [
            {"author": "fan_alex", "text": "Awesome post @mentor_sam!"},
            {"author": "fan_alex", "text": "Keep rocking!"},
            {"author": "dev_jane", "text": "Check out @python_guru for more"},
            {"author": "target_user", "text": "Thanks guys!"},
        ]
        res = analyze_comments_activity(comments, target_username="target_user")

        assert res["total_comments_parsed"] == 4
        commenters = {c["username"]: c["comment_count"] for c in res["top_commenters"]}
        assert commenters["fan_alex"] == 2
        assert commenters["dev_jane"] == 1
        assert "target_user" not in commenters

        # Mentioned handles in comments
        assert "mentor_sam" in res["mentioned_handles"]
        assert "python_guru" in res["mentioned_handles"]

    def test_analyze_likes_metrics_calculation(self):
        from app.core.engagement_analyzer import analyze_likes_metrics

        likes = [100, 200, 300, 400]
        metrics = analyze_likes_metrics(likes)

        assert metrics["total_likes"] == 1000
        assert metrics["avg_likes"] == 250
        assert metrics["min_likes"] == 100
        assert metrics["max_likes"] == 400
        assert metrics["posts_audited"] == 4

    def test_synthesize_engagement_summary_markdown(self):
        from app.core.engagement_analyzer import (
            analyze_tagged_posts,
            analyze_comments_activity,
            analyze_likes_metrics,
            synthesize_engagement_summary,
        )

        tagged = analyze_tagged_posts([{"author": "partner", "caption": "Gym workout session"}], target_username="athlete")
        cmts = analyze_comments_activity([{"author": "coach", "text": "Good set!"}], target_username="athlete")
        likes = analyze_likes_metrics([500, 1500])

        summary = synthesize_engagement_summary("athlete", tagged, cmts, likes)
        assert summary["username"] == "athlete"
        assert "partner" in summary["top_collaborators"]
        assert "coach" in summary["top_commenters"]
        assert "Fitness" in str(summary["detected_events"]) or "Gym" in str(summary["detected_events"])
        assert "### 🤝 Engagement & Interactive Intelligence: `@athlete`" in summary["markdown"]


# ─────────────────────────────────────────────────────────────────
# 2. Osintgram Adapter Engagement Command Tests
# ─────────────────────────────────────────────────────────────────

class TestOsintgramEngagementCommand:
    @pytest.mark.asyncio
    async def test_engagement_command_with_timeline_media(self):
        from app.tools.adapters.osintgram_adapter import OsintgramAdapter

        mock_user_data = {
            "edge_owner_to_timeline_media": {
                "edges": [
                    {
                        "node": {
                            "shortcode": "ABC123xyz",
                            "edge_liked_by": {"count": 1200},
                            "edge_media_to_comment": {
                                "edges": [
                                    {"node": {"text": "Incredible shot!", "owner": {"username": "best_friend"}}}
                                ]
                            },
                        }
                    }
                ]
            },
            "edge_user_to_photos_of_you": {
                "edges": [
                    {
                        "node": {
                            "shortcode": "TAG123",
                            "owner": {"username": "event_organizer"},
                            "edge_media_to_caption": {"edges": [{"node": {"text": "At the annual developer summit!"}}]},
                            "edge_liked_by": {"count": 350},
                        }
                    }
                ]
            }
        }

        import os
        os.environ["OSINTGRAM_HIKERAPI_TOKEN"] = "test_token"
        try:
            with patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter._fetch_hikerapi_user", new=AsyncMock(return_value=mock_user_data)), \
                 patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter._fetch_public_web_info", new=AsyncMock(return_value=None)):
                adapter = OsintgramAdapter()
                res = await adapter.execute_action("codestar", "engagement")
        finally:
            os.environ.pop("OSINTGRAM_HIKERAPI_TOKEN", None)

        assert res["command"] == "engagement"
        assert res["status"] in ("success", "partial")
        assert "tagged_analysis" in res
        assert "comments_analysis" in res
        assert "likes_metrics" in res
        assert res["likes_metrics"]["total_likes"] >= 1200
        assert "event_organizer" in res["summary"]["top_collaborators"]
        assert "best_friend" in res["summary"]["top_commenters"]


# ─────────────────────────────────────────────────────────────────
# 3. Interest Profiler Tagged Events Integration
# ─────────────────────────────────────────────────────────────────

class TestInterestProfilerEngagementIntegration:
    @pytest.mark.asyncio
    async def test_tagged_events_boost_tech_interest(self):
        from app.core.interest_profiler import build_interest_profile

        with patch("app.core.interest_profiler._gemini_synthesise", new=AsyncMock(return_value="Profile indicates a coder active in hackathons.")):
            profile = await build_interest_profile(
                username="junior_dev",
                bio="Learning code",
                tagged_events=["💻 Tech / Hackathon", "🏢 Industry Summit"],
                comments_sample=["Great python script!", "See you at the hackathon"],
                frequent_collaborators=["lead_engineer"],
            )

        assert any("Tech" in i or "Gaming" in i for i in profile["interests"])
        assert "junior_dev" in profile["markdown"]
        assert profile["confidence"] in ("medium", "high")


# ─────────────────────────────────────────────────────────────────
# 4. Gemini Tools Declaration & Dispatcher
# ─────────────────────────────────────────────────────────────────

class TestGeminiEngagementTools:
    def test_get_instagram_engagement_declaration(self):
        from app.core.gemini_tools import get_agentic_function_declarations

        decls = get_agentic_function_declarations()
        names = [d["name"] for d in decls]
        assert "get_instagram_engagement" in names

        decl = next(d for d in decls if d["name"] == "get_instagram_engagement")
        assert "username" in decl["parameters"]["required"]
        assert "engagement_type" in decl["parameters"]["properties"]
        assert decl["parameters"]["properties"]["engagement_type"]["enum"] == ["all", "tagged", "comments", "likes"]

    @pytest.mark.asyncio
    async def test_execute_agentic_tool_get_instagram_engagement(self):
        from app.core.gemini_tools import execute_agentic_tool

        mock_eng_res = {
            "command": "engagement",
            "status": "success",
            "username": "investigatee",
            "tagged_analysis": {"total_tagged_posts": 2, "detected_events": ["💻 Tech / Hackathon"]},
            "comments_analysis": {"top_commenters": [{"username": "friend", "comment_count": 3}]},
            "likes_metrics": {"total_likes": 5000, "avg_likes": 500, "posts_audited": 10},
            "summary": {
                "top_collaborators": ["tagger1"],
                "top_commenters": ["friend"],
                "detected_events": ["💻 Tech / Hackathon"],
            },
            "markdown": "### 🤝 Engagement",
        }

        with patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter.execute_action", new=AsyncMock(return_value=mock_eng_res)):
            res = await execute_agentic_tool("get_instagram_engagement", {"username": "investigatee", "engagement_type": "all"})

        assert res["tool"] == "get_instagram_engagement"
        assert res["status"] == "success"
        assert "tagged_analysis" in res
        assert "comments_analysis" in res
        assert "likes_metrics" in res
        assert "tagger1" in res["summary"]["top_collaborators"]

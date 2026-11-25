"""Tests for browser-side Safe Instagram Collector normalization & /ingest-ig-collector API."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.instagram_collector_ingest import ingest_browser_collected_instagram_data
from app.main import app


def _sample_collector_payload() -> dict:
    return {
        "source": "osintgpt_safe_browser_collector",
        "username": "swaraj_wattamwar1",
        "profile": {
            "id": "67138011694",
            "username": "swaraj_wattamwar1",
            "full_name": "Swaraj Wattamwar",
            "biography": "Building AI & exploring Singapore",
            "follower_count": 420,
            "following_count": 676,
            "is_private": False,
            "is_verified": False,
            "profile_pic_url_hd": "https://example.com/avatar.jpg",
        },
        "following": [
            {"username": "virat.kohli", "full_name": "Virat Kohli", "is_verified": True, "is_private": False},
            {"username": "thedigitalocean", "full_name": "DigitalOcean", "is_verified": True, "is_private": False},
            {"username": "postman_api", "full_name": "Postman", "is_verified": True, "is_private": False},
        ],
        "tagged_posts": [
            {
                "pk": "999001",
                "code": "DZjlkwCsdhh",
                "user": {"username": "lifew_ithsarthak", "full_name": "Sarthak", "pk": "11122"},
                "taken_at": 1750000000,
                "caption": {"text": "DO AI Meetup in Pune #postman #digitalocean"},
                "location": {"name": "Pune, India", "lat": 18.5204, "lng": 73.8567},
                "image_versions2": {"candidates": [{"url": "https://example.com/tagged1.jpg"}]},
                "like_count": 88,
                "comment_count": 4,
                "usertags": {
                    "in": [
                        {"user": {"username": "swaraj_wattamwar1", "pk": "67138011694"}},
                        {"user": {"username": "actualonexyz", "pk": "33344"}},
                    ]
                },
            }
        ],
        "highlights": [
            {
                "id": "highlight:18146497684560696",
                "title": "Singapore 🇸🇬",
                "cover_url": "https://example.com/hl_cover.jpg",
                "media_count": 5,
            }
        ],
        "highlight_items": [
            {
                "pk": "888001",
                "reel_id": "18146497684560696",
                "highlight_title": "Singapore 🇸🇬",
                "taken_at": 1749000000,
                "location": {"name": "Marina Bay Sands, Singapore"},
                "image_versions2": {"candidates": [{"url": "https://example.com/hl_frame1.jpg"}]},
                "reel_mentions": [
                    {"user": {"username": "actualonexyz", "full_name": "Actual One", "pk": "33344"}}
                ],
            }
        ],
        "comments": [
            {
                "text": "Crazyy event 🔥",
                "author": "swaraj_wattamwar1",
                "author_full_name": "Swaraj Wattamwar",
                "post_code": "DZjlkwCsdhh",
                "post_author": "lifew_ithsarthak",
                "post_caption": "DO AI Meetup in Pune",
                "post_image": "https://example.com/tagged1.jpg",
                "created_at": 1750000500,
            }
        ],
        "circuit_breaker_triggered": False,
        "circuit_breaker_reason": "",
    }


@pytest.mark.asyncio
async def test_ingest_browser_collected_instagram_data_full(monkeypatch) -> None:
    """Verify full browser collector payload produces interest, engagement, highlights, and map cards."""
    async def _fake_vision(*args, **kwargs):
        return {
            "event_type": "Tech Meetup",
            "setting": "Pune Conference Hall",
            "attire_and_style": "Smart casual",
            "ocr_text": ["DigitalOcean"],
            "scene_brief": "Mocked vision summary for test",
        }

    monkeypatch.setattr(
        "app.core.instagram_collector_ingest.analyze_instagram_media_item",
        _fake_vision,
    )

    res = await ingest_browser_collected_instagram_data(_sample_collector_payload())

    assert res["username"] == "swaraj_wattamwar1"
    assert res["social_graph"]["count"] == 3
    assert len(res["interest_profile"]["interests"]) > 0
    assert res["engagement"]["total_tagged_posts"] == 1
    assert res["engagement"]["total_comments_mined"] == 1
    assert len(res["engagement"]["network_graph"]["nodes"]) >= 2
    assert res["highlights"]["total_highlights"] == 1
    assert res["highlights"]["total_story_items"] == 1
    assert res["chrono_timeline"] is not None
    assert len(res["chrono_timeline"]["map_markers"]) >= 1
    assert "Safe Browser Collection Briefing" in res["message"]


@pytest.mark.asyncio
async def test_ingest_circuit_breaker_partial_data() -> None:
    """Verify partial collector data when circuit breaker stops early still succeeds cleanly."""
    partial = {
        "username": "partial_user",
        "profile": {"username": "partial_user", "id": "12345", "following_count": 50},
        "following": [{"username": "github", "full_name": "GitHub"}],
        "tagged_posts": [],
        "highlights": [],
        "highlight_items": [],
        "comments": [],
        "circuit_breaker_triggered": True,
        "circuit_breaker_reason": "HTTP 429 rate/auth shield",
    }

    res = await ingest_browser_collected_instagram_data(partial)
    assert res["username"] == "partial_user"
    assert res["highlights"] is None
    assert res["chrono_timeline"] is None
    assert "Circuit Breaker Activated" in res["message"]
    assert res["activity"][0]["badge"] == "PAUSED SAFE"


def test_ingest_ig_collector_endpoint(monkeypatch) -> None:
    """Verify POST /api/chat/ingest-ig-collector creates conversation and returns UI-ready cards."""
    async def _fake_vision(*args, **kwargs):
        return {"setting": "Tech Event", "scene_brief": "Mocked"}

    monkeypatch.setattr(
        "app.core.instagram_collector_ingest.analyze_instagram_media_item",
        _fake_vision,
    )

    client = TestClient(app)
    resp = client.post(
        "/api/chat/ingest-ig-collector",
        json={"collector_data": _sample_collector_payload()},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["conversation_id"]
    assert data["phase"] == "done"
    assert data["interest_profile"]["username"] == "swaraj_wattamwar1"
    assert data["engagement"]["total_tagged_posts"] == 1
    assert data["highlights"]["total_highlights"] == 1
    assert data["osintgram_hub"]["username"] == "swaraj_wattamwar1"

    # Verify /status returns rehydrated cards for ?c=<id> tab opening
    status_resp = client.get(f"/api/chat/conversations/{data['conversation_id']}/status")
    assert status_resp.status_code == 200
    st_data = status_resp.json()
    assert st_data["interest_profile"]["username"] == "swaraj_wattamwar1"
    assert st_data["engagement"]["total_tagged_posts"] == 1

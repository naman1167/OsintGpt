"""
Unit tests for Deep Instagram Media Forensics:
- Story Highlights decomposition & tagged companions.
- Chrono-Location timeline & collaborator tracking.
- Reverse search query generation & multimodal vision fallback.
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch

from app.core.instagram_highlights_extractor import (
    classify_highlight_title,
    generate_highlight_reverse_search_urls,
    fetch_highlight_reel_items,
    fetch_story_highlights,
)
from app.core.instagram_chrono_locator import (
    generate_post_reverse_search_urls,
    parse_post_timestamp,
    build_chrono_location_timeline,
    enrich_timeline_with_vision,
)
from app.core.vision_forensics import analyze_instagram_media_item


def test_classify_highlight_title():
    # 1. National flag emojis
    sg_matches = classify_highlight_title("🇸🇬")
    assert "✈️ Travel / Adventure" in sg_matches

    dubai_matches = classify_highlight_title("Dubai 2024")
    assert "✈️ Travel / Adventure" in dubai_matches

    # 2. Fitness & Gym
    gym_matches = classify_highlight_title("Workout / Gains 💪")
    assert "💪 Fitness / Health" in gym_matches

    # 3. Tech & Code
    tech_matches = classify_highlight_title("Coding / AI")
    assert "💻 Tech / Gaming" in tech_matches


def test_generate_reverse_search_urls():
    test_img = "https://instagram.example.com/photo.jpg"
    urls = generate_highlight_reverse_search_urls(test_img)
    assert "lens.google.com" in urls["google_lens"]
    assert "yandex.com" in urls["yandex_images"]
    assert "bing.com" in urls["bing_visual"]
    assert "tineye.com" in urls["tineye"]

    # Empty fallback
    empty_urls = generate_highlight_reverse_search_urls("")
    assert empty_urls["google_lens"] == "#"


def test_parse_post_timestamp():
    epoch, dt_str = parse_post_timestamp(1792521983)
    assert epoch == 1792521983
    assert "UTC" in dt_str

    epoch_none, dt_none = parse_post_timestamp(None)
    assert epoch_none is None
    assert dt_none == "Unknown Date"


@pytest.mark.asyncio
async def test_build_chrono_location_timeline_companions():
    raw_posts = [
        {
            "shortcode": "XYZ123",
            "image_url": "https://instagram.example.com/post1.jpg",
            "taken_at": 1792521983,
            "location": {"name": "Marina Bay Sands, Singapore", "lat": 1.2834, "lng": 103.8607},
            "caption": "Great evening with @piyushsethi863 and @alex_dev!",
            "tagged_users": ["piyushsethi863", "sarah_travels"],
            "likes": 120,
            "comments": 15,
        }
    ]

    with patch("app.core.instagram_chrono_locator.analyze_instagram_media_item", new_callable=AsyncMock) as mock_vision:
        mock_vision.return_value = {
            "event_type": "Social Dining",
            "setting": "Lounge",
            "people_count": 3,
            "companion_details": "Companions present",
            "ocr_text": [],
            "inferred_interests": ["✈️ Travel / Adventure"],
            "scene_brief": "Dinner at Marina Bay Sands.",
        }

        res = build_chrono_location_timeline("namansethiiii", raw_posts)
        res = await enrich_timeline_with_vision(res)

    assert res["total_posts"] == 1
    assert len(res["location_history"]) == 1
    assert "Singapore" in res["location_history"][0]["location"]

    # Check tagged companions aggregation
    companions = {c["username"]: c for c in res["tagged_companions"]}
    assert "piyushsethi863" in companions
    assert "sarah_travels" in companions
    assert "alex_dev" in companions  # Extracted from caption @alex_dev!
    assert "XYZ123" in companions["piyushsethi863"]["posts"]


@pytest.mark.asyncio
async def test_fetch_story_highlights_with_mocked_reels():
    mock_reel_data = {
        "reels": {
            "highlight:18026703323866178": {
                "items": [
                    {
                        "pk": 4012288065229785799,
                        "taken_at": 1792521983,
                        "media_type": 1,
                        "reel_mentions": [
                            {
                                "user": {
                                    "username": "piyushsethi863",
                                    "full_name": "Piyush Sethi",
                                    "pk": 58232620529,
                                }
                            }
                        ],
                        "image_versions2": {
                            "candidates": [{"url": "https://instagram.example.com/story1.jpg"}]
                        },
                    }
                ]
            }
        }
    }

    class MockResponse:
        status_code = 200
        def json(self):
            return mock_reel_data

    mock_resp = MockResponse()

    user_data = {
        "highlight_reels": [
            {
                "node": {
                    "id": "18026703323866178",
                    "title": "🇸🇬",
                    "cover_media": {"cropped_image_version": {"url": "https://instagram.example.com/cover.jpg"}},
                    "media_count": 1,
                }
            }
        ]
    }

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get, \
         patch("app.core.instagram_highlights_extractor.settings.INSTAGRAM_SESSION_ID", "dummy_session_id"), \
         patch("app.core.instagram_highlights_extractor.analyze_instagram_media_item", new_callable=AsyncMock) as mock_vision:

        mock_get.return_value = mock_resp
        mock_vision.return_value = {
            "event_type": "Scenic Travel",
            "setting": "Airport/Flight",
            "people_count": 0,
            "companion_details": "",
            "ocr_text": [],
            "inferred_interests": ["✈️ Travel / Adventure"],
            "scene_brief": "Flight to Singapore.",
        }

        res = await fetch_story_highlights("namansethiiii", user_data=user_data)

    assert res["total_highlights"] == 1
    assert len(res["highlights"]) == 1
    assert len(res["story_items"]) == 1
    assert len(res["tagged_companions"]) == 1
    comp = res["tagged_companions"][0]
    assert comp["username"] == "piyushsethi863"
    assert comp["count"] == 1
    assert "🇸🇬" in comp["highlights"]


@pytest.mark.asyncio
async def test_analyze_instagram_media_item_fallback():
    # Empty url should return fallback safely without exception
    res = await analyze_instagram_media_item("")
    assert res["event_type"] == "Unknown"
    assert res["scene_brief"] == "No direct media preview available."

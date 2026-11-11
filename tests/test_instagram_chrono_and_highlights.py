"""
Tests: Instagram Chrono-Location Timeline, Reverse Image Search & Story Highlights
  - app/core/instagram_chrono_locator.py: parse_post_timestamp, generate_post_reverse_search_urls, build_chrono_location_timeline
  - app/core/instagram_highlights_extractor.py: classify_highlight_title, fetch_story_highlights
  - app/core/gemini_tools.py: audit_instagram_chrono_timeline & audit_instagram_story_highlights tool declarations & dispatcher
  - app/core/agentic_dispatcher.py: _extract_clues_from_tool_output integration
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch

from app.core.instagram_chrono_locator import (
    build_chrono_location_timeline,
    generate_post_reverse_search_urls,
    parse_post_timestamp,
)
from app.core.instagram_highlights_extractor import (
    classify_highlight_title,
    fetch_story_highlights,
    generate_highlight_reverse_search_urls,
)
from app.core.gemini_tools import (
    execute_agentic_tool,
    get_agentic_function_declarations,
)
from app.core.agentic_dispatcher import _extract_clues_from_tool_output


class TestInstagramChronoLocator:
    def test_parse_post_timestamp_epoch_and_iso(self):
        # Epoch timestamp
        epoch, formatted = parse_post_timestamp(1710000000)
        assert epoch == 1710000000
        assert "2024-03-09" in formatted
        assert "UTC" in formatted

        # ISO format string
        epoch_iso, formatted_iso = parse_post_timestamp("2024-05-15T12:00:00Z")
        assert epoch_iso is not None
        assert "2024-05-15" in formatted_iso

        # Empty / None
        epoch_none, formatted_none = parse_post_timestamp(None)
        assert epoch_none is None
        assert formatted_none == "Unknown Date"

    def test_generate_post_reverse_search_urls(self):
        sample_img = "https://instagram.com/media/sample_test_image.jpg"
        rev = generate_post_reverse_search_urls(sample_img)

        assert "lens.google.com" in rev["google_lens"]
        assert "yandex.com/images" in rev["yandex_images"]
        assert "bing.com/images" in rev["bing_visual"]
        assert "tineye.com" in rev["tineye"]

        # Ensure url is encoded
        assert "https%3A%2F%2Finstagram.com" in rev["google_lens"]

        # Invalid fallback
        empty_rev = generate_post_reverse_search_urls("")
        assert empty_rev["google_lens"] == "#"

    def test_build_chrono_location_timeline_ordering_and_movement(self):
        raw_posts = [
            {
                "shortcode": "post_old",
                "taken_at": 1700000000,
                "location": {"name": "London, UK", "lat": 51.5074, "lng": -0.1278},
                "image_url": "https://img.cdn/p1.jpg",
                "caption": "Throwback post in London",
                "likes": 50,
                "comments": 5,
            },
            {
                "shortcode": "post_new",
                "taken_at": 1710000000,
                "location": {"name": "Dubai Marina", "lat": 25.0805, "lng": 55.1403},
                "image_url": "https://img.cdn/p2.jpg",
                "caption": "Recent trip to Dubai Marina!",
                "likes": 200,
                "comments": 25,
            },
            {
                "shortcode": "post_no_loc",
                "taken_at": 1705000000,
                "location": None,
                "image_url": "https://img.cdn/p3.jpg",
                "caption": "Studio selfie",
                "likes": 80,
                "comments": 10,
            },
        ]

        res = build_chrono_location_timeline("alice_investigator", raw_posts)
        assert res["username"] == "alice_investigator"
        assert res["total_posts"] == 3

        # Posts should be sorted descending by timestamp (newest first)
        assert res["posts"][0]["shortcode"] == "post_new"
        assert res["posts"][1]["shortcode"] == "post_no_loc"
        assert res["posts"][2]["shortcode"] == "post_old"

        # Check movement history contains the 2 geotagged locations
        loc_names = [l["location"] for l in res["location_history"]]
        assert "Dubai Marina" in loc_names
        assert "London, UK" in loc_names

        # Check reverse search links generated for all posts
        assert "lens.google.com" in res["posts"][0]["reverse_search"]["google_lens"]
        assert "yandex.com" in res["posts"][0]["reverse_search"]["yandex_images"]

        # Check markdown briefing generated
        assert "Chrono-Location Timeline" in res["markdown"]
        assert "Dubai Marina" in res["markdown"]


class TestInstagramHighlightsExtractor:
    def test_classify_highlight_title(self):
        assert "Travel / Adventure" in classify_highlight_title("🇸🇬")[0]
        assert "Fitness / Health" in classify_highlight_title("Gym & Heavy Lifts 💪")[0]
        assert "Travel / Adventure" in classify_highlight_title("Dubai / UAE 🌴")[0]
        assert "Tech / Gaming" in classify_highlight_title("Python Coding")[0]
        assert "Food / Cafes" in classify_highlight_title("Sushi & Fine Dining")[0]
        assert "Music / Gigs" in classify_highlight_title("Music Concert")[0]
        assert "Fashion / Aesthetic" in classify_highlight_title("OOTD Fashion")[0]
        assert "Cars / Automobiles" in classify_highlight_title("Supercars / BMW")[0]
        assert classify_highlight_title("Random Unmatched Title") == []

    @pytest.mark.asyncio
    async def test_fetch_story_highlights_with_mock_user_data(self):
        mock_user_data = {
            "highlights": [
                {"id": "hl_1", "title": "Gym Life", "cover_url": "https://img.cdn/c1.jpg", "media_count": 8},
                {"id": "hl_2", "title": "Euro Trip 2024", "cover_url": "https://img.cdn/c2.jpg", "media_count": 15},
            ]
        }
        res = await fetch_story_highlights("target_user", existing_user_data=mock_user_data)
        assert res["username"] == "target_user"
        assert res["total_highlights"] == 2
        assert any("Fitness" in i for i in res["inferred_interests"])
        assert any("Travel" in i for i in res["inferred_interests"])
        assert "Story Highlights" in res["markdown"]
        # Verify 1-click reverse search URLs attached to each highlight
        assert len(res["highlights"]) == 2
        for hl in res["highlights"]:
            assert "reverse_search" in hl
            assert "google_lens" in hl["reverse_search"]
            assert "lens.google.com" in hl["reverse_search"]["google_lens"]
            assert "yandex.com/images" in hl["reverse_search"]["yandex_images"]
            assert "bing.com/images" in hl["reverse_search"]["bing_visual"]
            assert "tineye.com" in hl["reverse_search"]["tineye"]

    def test_generate_highlight_reverse_search_urls(self):
        sample_cover = "https://instagram.flko1-1.fna.fbcdn.net/v/t51.2885-15/sample_hl_cover.jpg"
        rev = generate_highlight_reverse_search_urls(sample_cover)
        assert "lens.google.com" in rev["google_lens"]
        assert "yandex.com/images" in rev["yandex_images"]
        assert "bing.com/images" in rev["bing_visual"]
        assert "tineye.com" in rev["tineye"]
        assert "sample_hl_cover.jpg" in rev["google_lens"]


class TestGeminiToolsAndAgenticChaining:
    def test_tool_declarations_include_timeline_and_highlights(self):
        decls = get_agentic_function_declarations()
        names = {d["name"] for d in decls}
        assert "audit_instagram_chrono_timeline" in names
        assert "audit_instagram_story_highlights" in names

    @pytest.mark.asyncio
    async def test_execute_agentic_tool_chrono_timeline(self):
        mock_timeline = {
            "status": "success",
            "timeline": {
                "total_posts": 1,
                "posts": [
                    {
                        "shortcode": "abc123xyz",
                        "post_url": "https://instagram.com/p/abc123xyz/",
                        "location_name": "San Francisco",
                        "reverse_search": {"google_lens": "https://lens.google.com/test"},
                    }
                ],
                "location_history": [{"location": "San Francisco", "timestamp": "2024-01-01 UTC"}],
            },
            "markdown": "Mock Timeline Markdown",
        }

        with patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter.execute_action", new_callable=AsyncMock) as mock_exec:
            mock_exec.return_value = mock_timeline
            out = await execute_agentic_tool("audit_instagram_chrono_timeline", {"username": "test_user", "limit": 5})

            assert out["status"] == "success"
            assert out["username"] == "test_user"
            assert out["total_posts"] == 1
            assert len(out["posts"]) == 1
            assert out["location_history"][0]["location"] == "San Francisco"

    @pytest.mark.asyncio
    async def test_execute_agentic_tool_story_highlights(self):
        mock_high = {
            "status": "success",
            "highlights": {
                "total_highlights": 1,
                "highlights": [{"id": "h1", "title": "Gym Freak", "category": "Gym / Fitness"}],
                "inferred_interests": ["Gym / Fitness"],
            },
            "markdown": "Mock Highlights Markdown",
        }

        with patch("app.tools.adapters.osintgram_adapter.OsintgramAdapter.execute_action", new_callable=AsyncMock) as mock_exec:
            mock_exec.return_value = mock_high
            out = await execute_agentic_tool("audit_instagram_story_highlights", {"username": "fitness_target"})

            assert out["status"] == "success"
            assert out["username"] == "fitness_target"
            assert out["total_highlights"] == 1
            assert "Gym / Fitness" in out["inferred_interests"]

    def test_extract_clues_from_chrono_and_highlights(self):
        chrono_data = {
            "timeline": [
                {"location_name": "Goa Beach Resort", "formatted_date": "2024-02-14 UTC"},
                {"location_name": "Mumbai Bandra", "formatted_date": "2024-03-01 UTC"},
            ]
        }
        clues_chrono = _extract_clues_from_tool_output("audit_instagram_chrono_timeline", chrono_data)
        assert any(c["type"] == "location" and "Goa Beach Resort" in c["value"] for c in clues_chrono)
        assert any(c["type"] == "location" and "Mumbai Bandra" in c["value"] for c in clues_chrono)

        highlights_data = {
            "highlights": [
                {"title": "CrossFit 2024"},
                {"title": "Switzerland ✈️"},
            ],
            "inferred_interests": ["Gym / Fitness", "Travel & Places"],
        }
        clues_high = _extract_clues_from_tool_output("audit_instagram_story_highlights", highlights_data)
        assert any(c["type"] == "note" and c["value"] == "CrossFit 2024" for c in clues_high)
        assert any(c["type"] == "note" and c["value"] == "Gym / Fitness" for c in clues_high)

"""
Tests for Instagram Authenticated Tagged Posts & Outbound Comments Discovery Hunter.
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.core.instagram_tagged_and_comments_hunter import (
    generate_tagged_reverse_search_urls,
    fetch_authenticated_tagged_posts,
    mine_target_comments_and_conversations,
    synthesize_tagged_and_comments_ledger,
)
from app.core.vision_forensics import analyze_instagram_media_item


class TestInstagramTaggedAndCommentsHunter:

    def test_generate_tagged_reverse_search_urls_valid(self):
        url = "https://instagram.fna.fbcdn.net/v/sample.jpg"
        links = generate_tagged_reverse_search_urls(url)
        assert "lens.google.com" in links["google_lens"]
        assert "yandex.com/images" in links["yandex_images"]
        assert "bing.com/images" in links["bing_visual"]
        assert "tineye.com" in links["tineye"]

    def test_generate_tagged_reverse_search_urls_empty(self):
        links = generate_tagged_reverse_search_urls("")
        assert links["google_lens"] == "#"
        assert links["yandex_images"] == "#"

    @pytest.mark.asyncio
    async def test_fetch_authenticated_tagged_posts_parsing(self):
        mock_feed_data = {
            "items": [
                {
                    "pk": 3583851358149247209,
                    "code": "DG8ZdJ6SYDp",
                    "taken_at": 1741448396,
                    "user": {
                        "username": "only.msb",
                        "full_name": "MSB",
                        "pk": 11223344,
                        "profile_pic_url": "https://example.com/msb.jpg",
                    },
                    "location": {
                        "name": "Jio World Convention Centre",
                        "address": "Bandra Kurla Complex, Mumbai",
                        "lat": 19.06523,
                        "lng": 72.86235,
                    },
                    "caption": {"text": "Mumbai Tech Week 2025 - Day 2\n#mumbaitechweek2025"},
                    "image_versions2": {
                        "candidates": [{"url": "https://example.com/candid.jpg"}]
                    },
                    "usertags": {
                        "in": [
                            {"user": {"username": "namansethiiii", "pk": 45218786983}},
                            {"user": {"username": "harsh_mishra_187", "pk": 68428517804}},
                        ]
                    },
                    "like_count": 42,
                    "comment_count": 5,
                }
            ]
        }

        with patch("app.core.instagram_tagged_and_comments_hunter._get_mobile_auth_headers") as mock_auth, \
             patch("httpx.AsyncClient.get") as mock_get:
            mock_auth.return_value = ({"Authorization": "Bearer IGT:2:test"}, "30497832835")
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = mock_feed_data
            mock_get.return_value = mock_resp

            posts = await fetch_authenticated_tagged_posts(
                user_id="45218786983",
                target_username="namansethiiii",
            )

            assert len(posts) == 1
            p = posts[0]
            assert p["code"] == "DG8ZdJ6SYDp"
            assert p["author"]["username"] == "only.msb"
            assert p["location"]["name"] == "Jio World Convention Centre"
            assert "Mumbai Tech Week 2025" in p["caption"]
            assert p["likes"] == 42
            assert p["reverse_search"]["google_lens"] != "#"
            # Verify co-tagged companion extraction
            co_tags = [u["username"] for u in p["co_tagged_users"]]
            assert "harsh_mishra_187" in co_tags

    @pytest.mark.asyncio
    async def test_mine_target_comments_and_conversations(self):
        tagged_items = [
            {
                "pk": 3970261937192886113,
                "code": "DcZNDJPot9h",
                "post_url": "https://www.instagram.com/p/DcZNDJPot9h/",
                "author": {"username": "isthat__sahil"},
            }
        ]

        mock_comments_data = {
            "comments": [
                {
                    "user": {"username": "namansethiiii", "full_name": "Naman Sethi"},
                    "text": "😂😂😂",
                    "created_at": 1724440000,
                },
                {
                    "user": {"username": "nidhi_tripathi27", "full_name": "Nidhi Tripathi"},
                    "text": "Naman panoti nahii bss average hai re😬😂",
                    "created_at": 1724440100,
                },
                {
                    "user": {"username": "random_stranger", "full_name": "Random"},
                    "text": "Nice reel bro",
                    "created_at": 1724440200,
                },
            ]
        }

        with patch("app.core.instagram_tagged_and_comments_hunter._get_mobile_auth_headers") as mock_auth, \
             patch("httpx.AsyncClient.get") as mock_get:
            mock_auth.return_value = ({"Authorization": "Bearer IGT:2:test"}, "30497832835")
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = mock_comments_data
            mock_get.return_value = mock_resp

            comments = await mine_target_comments_and_conversations(
                target_username="namansethiiii",
                tagged_items=tagged_items,
                target_full_name="Naman Sethi",
            )

            assert len(comments) == 2
            # 1. Target's own comment
            tc = next(c for c in comments if c["is_target"])
            assert tc["author"] == "namansethiiii"
            assert tc["text"] == "😂😂😂"
            assert tc["post_code"] == "DcZNDJPot9h"

            # 2. Peer mentioning target
            pm = next(c for c in comments if c["is_mention"])
            assert pm["author"] == "nidhi_tripathi27"
            assert "Naman panoti" in pm["text"]

    def test_synthesize_tagged_and_comments_ledger(self):
        tagged_posts = [
            {
                "author": {"username": "only.msb"},
                "taken_at_utc": "2025-03-08 15:39:56 UTC",
                "location": {"name": "Jio World Convention Centre"},
                "caption": "Mumbai Tech Week 2025",
                "post_url": "https://www.instagram.com/p/DG8ZdJ6SYDp/",
                "reverse_search": {"google_lens": "https://lens.google.com/test"},
                "co_tagged_users": [
                    {"username": "harsh_mishra_187", "is_target": False},
                    {"username": "namansethiiii", "is_target": True},
                ],
            }
        ]
        mined_comments = [
            {
                "author": "namansethiiii",
                "is_target": True,
                "is_mention": False,
                "text": "Superb session!",
                "post_author": "only.msb",
                "post_url": "https://www.instagram.com/p/DG8ZdJ6SYDp/",
                "created_at_utc": "2025-03-08 16:00:00 UTC",
            }
        ]

        ledger = synthesize_tagged_and_comments_ledger("namansethiiii", tagged_posts, mined_comments)
        assert ledger["total_tagged_posts"] == 1
        assert ledger["total_mined_comments"] == 1
        assert "💻 Mumbai Tech Week 2025" in ledger["detected_events"]
        assert "Jio World Convention Centre" in ledger["detected_locations"]
        assert ledger["co_tagged_inner_circle"][0]["username"] == "harsh_mishra_187"
        assert "DG8ZdJ6SYDp" in ledger["markdown"]
        assert "Superb session!" in ledger["markdown"]

    @pytest.mark.asyncio
    async def test_analyze_instagram_media_item_fallback_guarantees_scene_brief(self):
        # Empty image URL
        res = await analyze_instagram_media_item("", context={"date": "2026-10-20", "location": "Singapore"})
        assert "scene_brief" in res
        assert len(res["scene_brief"]) > 10

        # Non-resolving URL without network
        res2 = await analyze_instagram_media_item(
            "https://invalid-non-existent-domain.com/photo.jpg",
            context={"date": "2026-10-12 16:12:25 UTC", "location": "Changi Airport", "tagged": ["piyushsethi863"]},
        )
        assert res2["scene_brief"]
        assert "Changi Airport" in res2["scene_brief"]
        assert "piyushsethi863" in res2["scene_brief"]

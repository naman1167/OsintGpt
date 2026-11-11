"""
Tests: Autonomous Reverse Search Crawler & Cross-Platform Profile Prober
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.core.reverse_search_crawler import (
    crawl_bing_visual_matches,
    probe_cross_platform_profiles,
    _classify_platform,
)
from app.core.vision_forensics import inspect_media_target


class TestReverseSearchCrawler:
    def test_classify_platform(self):
        assert _classify_platform("https://linkedin.com/in/test", "linkedin.com") == "LinkedIn"
        assert _classify_platform("https://threads.net/@user", "threads.net") == "Threads"
        assert _classify_platform("https://pinterest.com/pin/123", "pinterest.com") == "Pinterest"
        assert _classify_platform("https://example.com/page", "example.com") == "Web"

    @pytest.mark.asyncio
    async def test_crawl_bing_visual_matches_empty_url(self):
        matches = await crawl_bing_visual_matches("")
        assert matches == []
        matches_invalid = await crawl_bing_visual_matches("not_a_url")
        assert matches_invalid == []

    @pytest.mark.asyncio
    async def test_crawl_bing_visual_matches_mocked(self):
        mock_html = """
        <html>
            <body>
                <a href="https://www.linkedin.com/posts/sample-post" title="Sample Profile Post">LinkedIn Post</a>
                <a href="https://coiour-my-world.tumblr.com/image/123">Tumblr Image</a>
                <a href="https://bing.com/search?q=123">Internal Bing Link</a>
                <a href="https://example.com/test-photo" aria-label="Photo Page">Example Photo</a>
            </body>
        </html>
        """
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = mock_html

        with patch("httpx.AsyncClient.get", AsyncMock(return_value=mock_resp)):
            matches = await crawl_bing_visual_matches("https://cdn.example.com/avatar.jpg", max_results=5)

            assert len(matches) == 3
            platforms = [m["platform"] for m in matches]
            assert "LinkedIn" in platforms
            assert "Tumblr" in platforms
            assert "Web" in platforms
            # Internal Bing link must be filtered out
            assert not any("bing.com" in m["domain"] for m in matches)

    @pytest.mark.asyncio
    async def test_probe_cross_platform_profiles_mocked(self):
        async def mock_probe_get(url, *args, **kwargs):
            mock = MagicMock()
            if "pinterest.com" in url:
                mock.status_code = 200
                mock.text = "Pinterest User Profile"
            elif "threads.net" in url:
                mock.status_code = 200
                mock.text = "Threads User"
            elif "github.com" in url:
                mock.status_code = 200
                mock.json.return_value = {"login": "testuser", "id": 1234}
            else:
                mock.status_code = 404
                mock.text = "Not Found"
            return mock

        with patch("httpx.AsyncClient.get", side_effect=mock_probe_get):
            profiles = await probe_cross_platform_profiles("testuser")

            assert len(profiles) == 3
            p_names = [p["platform"] for p in profiles]
            assert "Pinterest" in p_names
            assert "Threads" in p_names
            assert "GitHub" in p_names
            assert all(p["username"] == "testuser" for p in profiles)

    @pytest.mark.asyncio
    async def test_inspect_media_target_integration(self):
        mock_img_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00\xff\xdb"
        mock_dl_resp = MagicMock()
        mock_dl_resp.status_code = 200
        mock_dl_resp.content = mock_img_bytes
        mock_dl_resp.headers = {"content-type": "image/jpeg"}

        mock_bing_matches = [
            {"platform": "LinkedIn", "domain": "linkedin.com", "title": "Target Profile", "url": "https://linkedin.com/in/target"}
        ]
        mock_profiles = [
            {"platform": "Pinterest", "username": "targetuser", "url": "https://pinterest.com/targetuser/", "domain": "pinterest.com", "status": "Verified Active Profile"}
        ]
        mock_vision = {
            "ocr_text": ["SAMPLE_BADGE"],
            "landmarks": ["Big Ben"],
            "asset_category": "real_person_photo",
            "visual_clues": ["Navy suit"],
            "visual_summary": "Portrait of an individual in professional attire.",
        }

        with patch("httpx.AsyncClient.get", AsyncMock(return_value=mock_dl_resp)), \
             patch("app.core.reverse_search_crawler.crawl_bing_visual_matches", AsyncMock(return_value=mock_bing_matches)), \
             patch("app.core.reverse_search_crawler.probe_cross_platform_profiles", AsyncMock(return_value=mock_profiles)), \
             patch("app.core.vision_forensics.analyze_image_with_vision", AsyncMock(return_value=mock_vision)):

            res = await inspect_media_target(
                image_url="https://cdn.example.com/target_avatar.jpg",
                target_handle="targetuser",
                platform="Instagram"
            )

            assert res["image_url"] == "https://cdn.example.com/target_avatar.jpg"
            assert res["target_handle"] == "targetuser"
            assert len(res["matched_profiles"]) == 1
            assert res["matched_profiles"][0]["platform"] == "Pinterest"
            assert len(res["reverse_matches"]) == 1
            assert res["reverse_matches"][0]["domain"] == "linkedin.com"
            assert "Bing Visual Search" in res["autonomous_summary"]
            assert "Pinterest" in res["autonomous_summary"]
            assert res["vision"]["asset_category"] == "real_person_photo"

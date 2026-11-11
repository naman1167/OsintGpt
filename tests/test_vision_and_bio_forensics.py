import io
import pytest
from PIL import Image
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient

from app.main import app
from app.core.bio_extractor import extract_regex_entities, extract_bio_entities
from app.core.vision_forensics import (
    generate_reverse_image_urls,
    extract_exif_metadata,
    inspect_media_target,
)


def create_dummy_image_bytes(format="JPEG", size=(200, 200), color=(100, 200, 100)) -> bytes:
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format=format)
    return buf.getvalue()


class TestBioExtractor:
    def test_extract_regex_entities_handles_and_contact(self):
        sample_bio = (
            "Cybersecurity Lead | Follow my work @security_ninja | "
            "TG: t.me/secops_lead | contact: ops@intelcorp.org | "
            "delhi ➔ bangalore"
        )
        entities = extract_regex_entities(sample_bio, external_links=["https://linktr.ee/ninja_profile"])
        
        # Verify handles / usernames
        usernames = [e["value"] for e in entities if e["type"] == "username"]
        assert "security_ninja" in usernames
        assert "secops_lead" in usernames
        
        # Verify email
        emails = [e["value"] for e in entities if e["type"] == "email"]
        assert "ops@intelcorp.org" in emails
        
        # Verify locations
        locations = [e["value"] for e in entities if e["type"] == "location"]
        assert "Delhi" in locations
        assert "Bangalore" in locations
        
        # Verify linktree URL
        urls = [e["value"] for e in entities if e["type"] == "url"]
        assert any("linktr.ee" in u for u in urls)

    @pytest.mark.asyncio
    async def test_extract_bio_entities_fallback(self):
        bio = "DevOps Engineer | @cloud_dev | email: dev@example.com"
        with patch("app.core.bio_extractor._query_ollama", return_value=None), \
             patch("app.core.bio_extractor._query_gemini", return_value=None):
            result = await extract_bio_entities(bio)
            assert "entities" in result
            values = [e["value"] for e in result["entities"]]
            assert "cloud_dev" in values
            assert "dev@example.com" in values


class TestVisionForensics:
    def test_generate_reverse_image_urls(self):
        test_url = "https://images.example.com/profiles/avatar123.jpg"
        rev = generate_reverse_image_urls(test_url)
        
        assert "google_lens" in rev
        assert "lens.google.com" in rev["google_lens"]
        assert "yandex" in rev
        assert "yandex.com/images/search" in rev["yandex"]
        assert "bing_visual" in rev
        assert "bing.com/images/search" in rev["bing_visual"]
        assert "tineye" in rev
        assert "tineye.com/search" in rev["tineye"]

    def test_extract_exif_metadata_clean_image(self):
        img_bytes = create_dummy_image_bytes(format="JPEG", size=(150, 150))
        meta = extract_exif_metadata(img_bytes)
        
        assert meta["has_exif"] is False
        assert "stripped" in meta["note"].lower()
        assert meta["dimensions"] == "150x150"
        assert meta["format"] == "JPEG"

    @pytest.mark.asyncio
    async def test_inspect_media_target(self):
        img_bytes = create_dummy_image_bytes()
        
        # Mock httpx AsyncClient response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = img_bytes
        mock_response.headers = {"content-type": "image/jpeg"}

        with patch("httpx.AsyncClient.get", AsyncMock(return_value=mock_response)), \
             patch("app.core.vision_forensics.analyze_image_with_vision", AsyncMock(return_value={
                 "asset_category": "PROFILE_PHOTO",
                 "ocr_text": ["DEFCON", "2024"],
                 "landmarks": ["Red Fort"],
                 "visual_summary": "Individual standing in front of monument",
             })):
            
            res = await inspect_media_target(
                image_url="https://example.com/pic.jpg",
                target_handle="target_user",
                platform="instagram"
            )
            
            assert res["target_handle"] == "target_user"
            assert res["platform"] == "instagram"
            assert res["reverse_search"]["google_lens"] is not None
            assert res["vision"]["ocr_text"] == ["DEFCON", "2024"]


class TestMediaForensicsAPI:
    def setup_method(self):
        self.client = TestClient(app)

    def test_media_forensics_endpoint(self):
        # 1. Create a conversation via POST /api/chat/conversations
        init_res = self.client.post("/api/chat/conversations", json={"initial_message": "Investigate @testuser"})
        assert init_res.status_code == 200
        cid = init_res.json()["conversation_id"]

        # 2. Call media forensics endpoint with mocked inspect_media_target
        mock_forensics = {
            "image_url": "https://cdn.example.com/avatar.jpg",
            "target_handle": "testuser",
            "platform": "instagram",
            "exif": {"has_exif": False, "note": "EXIF stripped by platform CDN"},
            "reverse_search": {
                "google_lens": "https://lens.google.com/uploadbyurl?url=test",
                "yandex": "https://yandex.com/images/search?rpt=imageview&url=test",
            },
            "vision": {
                "asset_category": "AVATAR",
                "ocr_text": ["GOOGLE"],
                "landmarks": [],
                "visual_summary": "Corporate profile picture",
            },
        }

        with patch("app.core.vision_forensics.inspect_media_target", AsyncMock(return_value=mock_forensics)):
            forensics_res = self.client.post(
                f"/api/chat/conversations/{cid}/media-forensics",
                json={
                    "image_url": "https://cdn.example.com/avatar.jpg",
                    "target_handle": "testuser",
                    "platform": "instagram"
                }
            )

            assert forensics_res.status_code == 200
            data = forensics_res.json()
            assert "media_forensics" in data
            mf = data["media_forensics"]
            assert mf["target_handle"] == "testuser"
            assert "reverse_search" in mf
            assert "google_lens" in mf["reverse_search"]

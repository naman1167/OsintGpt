"""Unit tests for ReverseImageLauncherAdapter — manual links, no auto-upload."""

import pytest

from app.tools.adapters.reverse_image_launcher import (
    ReverseImageLauncherAdapter,
    generate_reverse_image_url,
)
from app.tools.osint_base import OSINTToolInput


@pytest.fixture()
def adapter() -> ReverseImageLauncherAdapter:
    return ReverseImageLauncherAdapter()


IMAGE_URL = "https://example.com/evidence_photo.jpg"


class TestGenerateReverseImageUrl:
    def test_google_lens_url_format(self) -> None:
        url = generate_reverse_image_url("google_lens", IMAGE_URL)
        assert url is not None
        assert "lens.google.com" in url
        assert "lens.google.com/uploadbyurl" in url

    def test_bing_visual_url_format(self) -> None:
        url = generate_reverse_image_url("bing_visual", IMAGE_URL)
        assert url is not None
        assert "bing.com" in url

    def test_yandex_images_url_format(self) -> None:
        url = generate_reverse_image_url("yandex_images", IMAGE_URL)
        assert url is not None
        assert "yandex.com" in url

    def test_tineye_url_format(self) -> None:
        url = generate_reverse_image_url("tineye", IMAGE_URL)
        assert url is not None
        assert "tineye.com" in url

    def test_unknown_provider_returns_none(self) -> None:
        url = generate_reverse_image_url("face_search_engine", IMAGE_URL)
        assert url is None

    def test_url_is_encoded(self) -> None:
        url = generate_reverse_image_url("google_lens", "https://example.com/image with spaces.jpg")
        assert url is not None
        assert " " not in url


class TestReverseImageLauncherAdapter:
    @pytest.mark.asyncio
    async def test_requires_confirmation(self, adapter: ReverseImageLauncherAdapter) -> None:
        """Confirmation required before generating links to external providers."""
        result = await adapter.execute(
            OSINTToolInput(
                input_type="image_ref",
                value=IMAGE_URL,
                user_confirmed=False,
            )
        )
        assert result.status == "confirmation_required"

    @pytest.mark.asyncio
    async def test_generates_all_four_providers(self, adapter: ReverseImageLauncherAdapter) -> None:
        """All four reverse-image providers must be represented in evidence_items."""
        result = await adapter.execute(
            OSINTToolInput(input_type="image_ref", value=IMAGE_URL, user_confirmed=True)
        )
        assert result.status == "manual_action_required"
        assert len(result.evidence_items) == 4
        providers = [ev.raw_data.get("provider") for ev in result.evidence_items]
        provider_str = " ".join(str(p) for p in providers).lower()
        assert "google" in provider_str
        assert "bing" in provider_str
        assert "yandex" in provider_str
        assert "tineye" in provider_str

    @pytest.mark.asyncio
    async def test_upload_required_always_true(self, adapter: ReverseImageLauncherAdapter) -> None:
        """upload_required must be True for every provider (no silent upload)."""
        result = await adapter.execute(
            OSINTToolInput(input_type="image_ref", value=IMAGE_URL, user_confirmed=True)
        )
        for ev in result.evidence_items:
            assert ev.normalized_fields.get("upload_required") is True

    @pytest.mark.asyncio
    async def test_identity_proof_always_false(self, adapter: ReverseImageLauncherAdapter) -> None:
        """identity_proof must always be False — these are leads, not identity proof."""
        result = await adapter.execute(
            OSINTToolInput(input_type="image_ref", value=IMAGE_URL, user_confirmed=True)
        )
        for ev in result.evidence_items:
            assert ev.normalized_fields.get("identity_proof") is False

    @pytest.mark.asyncio
    async def test_privacy_warning_present_for_all_providers(
        self, adapter: ReverseImageLauncherAdapter
    ) -> None:
        """Privacy warning must be present in every evidence item."""
        result = await adapter.execute(
            OSINTToolInput(input_type="image_ref", value=IMAGE_URL, user_confirmed=True)
        )
        for ev in result.evidence_items:
            raw = ev.raw_data
            assert raw.get("privacy_warning"), "privacy_warning must be non-empty"
            assert raw.get("upload_required") is True

    @pytest.mark.asyncio
    async def test_empty_image_ref_invalid_input(
        self, adapter: ReverseImageLauncherAdapter
    ) -> None:
        result = await adapter.execute(
            OSINTToolInput(input_type="image_ref", value="", user_confirmed=True)
        )
        assert result.status == "invalid_input"

    @pytest.mark.asyncio
    async def test_health_check(self, adapter: ReverseImageLauncherAdapter) -> None:
        assert await adapter.health_check() is True

    def test_no_face_search_in_providers(self, adapter: ReverseImageLauncherAdapter) -> None:
        """No face-recognition service must appear in provider metadata."""
        from app.tools.adapters.reverse_image_launcher import _PROVIDERS

        provider_names = [p["name"] for p in _PROVIDERS]
        face_services = ["pimeyes", "facecheck", "findmyfacemates", "betaface", "faceplusplus"]
        for face_svc in face_services:
            assert face_svc not in provider_names, (
                f"Face recognition service '{face_svc}' must not appear in reverse image launchers."
            )

    def test_disclaimer_is_non_accusatory(self, adapter: ReverseImageLauncherAdapter) -> None:
        d = adapter.metadata.limitations_disclaimer.lower()
        assert "not prove" in d or "not identity" in d or "do not" in d


class TestNoBulkUpload:
    @pytest.mark.asyncio
    async def test_adapter_never_makes_network_requests(
        self, adapter: ReverseImageLauncherAdapter
    ) -> None:
        """The launcher adapter must not make any HTTP requests — only generate URLs."""
        import app.tools.adapters.reverse_image_launcher as rl_module

        # Verify httpx is not imported in the module (no network calls needed)
        assert not hasattr(rl_module, "httpx"), (
            "reverse_image_launcher must not import httpx (no network calls)"
        )

        # Even with confirmed=True, only manual links are generated
        result = await adapter.execute(
            OSINTToolInput(input_type="image_ref", value=IMAGE_URL, user_confirmed=True)
        )
        assert result.status == "manual_action_required"
        # Confirm evidence items have launch_url (local-only generation)
        for ev in result.evidence_items:
            assert ev.raw_data.get("launch_url"), "Each provider must have a local launch_url"

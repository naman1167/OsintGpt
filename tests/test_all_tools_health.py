import tempfile
import os
import pytest
from PIL import Image

from app.core.gemini_tools import execute_agentic_tool
from app.tools.osint_base import OSINTToolInput
from app.tools.registry import OSINT_ADAPTERS, get_osint_tools_summary


def test_registry_summary_configured_tools():
    summary = get_osint_tools_summary()
    by_name = {t["name"]: t for t in summary}

    expected_configured = [
        "ipquery",
        "dns_domain",
        "rdap",
        "local_url_heuristics",
        "file_hash",
        "urlhaus_lookup",
        "bitcoin_format",
        "ethereum_format",
        "blockstream_esplora",
        "phone_phonenumbers",
        "phoneinfoga",
        "whatsapp_probe",
        "ignorant",
        "libphonenumber",
        "exiftool",
        "imagehash",
        "tesseract",
        "face_quality",
        "networkx_graph",
        "nominatim",
        "map_links",
        "reverse_image_launcher",
        "image_context",
        "sherlock",
        "osintgram",
        "username_variants",
        "profile_bio_scraper",
        "email_permutation",
        "dork_search",
        "dork_executor",
        "wayback_machine",
        "toutatis",
        "crosslinked",
        "holehe",
        "github_commit_recon",
        "gravatar_probe",
    ]

    for name in expected_configured:
        assert name in by_name, f"Missing tool {name} in registry"
        assert by_name[name]["status"] == "configured", (
            f"Tool '{name}' expected status='configured', got '{by_name[name]['status']}'"
        )


@pytest.mark.asyncio
async def test_gravatar_probe_no_validation_error():
    adapter = OSINT_ADAPTERS["gravatar_probe"]()
    out = await adapter.execute(
        OSINTToolInput(
            input_type="email",
            value="definitely_nonexistent_test_991122@gmail.com",
            user_confirmed=True,
        )
    )
    assert out.status in ("partial", "success")


@pytest.mark.asyncio
async def test_image_adapters_local_and_ocr_fallback():
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tf:
        Image.new("RGB", (120, 120), color=(90, 130, 170)).save(tf.name, format="JPEG")
        img_path = tf.name

    try:
        for name in ("exiftool", "imagehash", "face_quality", "tesseract"):
            adapter = OSINT_ADAPTERS[name]()
            out = await adapter.execute(
                OSINTToolInput(input_type="image_ref", value=img_path, user_confirmed=True)
            )
            assert out.status in ("success", "partial"), f"{name} failed: {out.error_message}"
            assert len(out.evidence_items) >= 1
    finally:
        if os.path.exists(img_path):
            os.unlink(img_path)


@pytest.mark.asyncio
async def test_gemini_agentic_tools_clean_execution():
    # Previously broken tools due to raw_payload AttributeError
    res_domain = await execute_agentic_tool("investigate_domain", {"domain": "github.com"})
    assert res_domain["status"] == "success"
    assert len(res_domain["dns_records"]["a"]) >= 1

    res_phone = await execute_agentic_tool("trace_phone_number", {"phone_number": "+14155552671"})
    assert res_phone["status"] in ("success", "partial")
    assert res_phone["e164"].startswith("+1")

    res_social = await execute_agentic_tool(
        "lookup_social_profiles", {"username": "octocat", "specific_platforms": ["GitHub"]}
    )
    assert res_social["status"] in ("success", "not_checked")
    assert "matches" in res_social

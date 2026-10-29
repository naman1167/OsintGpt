from unittest.mock import patch

import httpx
import pytest

from app.config import settings
from app.tools.adapters.urlhaus_adapter import URLhausAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.mark.asyncio
async def test_urlhaus_disabled_by_default() -> None:
    adapter = URLhausAdapter()
    with patch.object(settings, "ENABLE_URLHAUS", False):
        out = await adapter.execute(
            OSINTToolInput(
                input_type="url", value="https://malicious.com/payload.exe", user_confirmed=True
            )
        )
        assert out.status == "disabled"
        assert "disabled" in (out.error_message or "").lower()


@pytest.mark.asyncio
async def test_urlhaus_confirmation_required() -> None:
    adapter = URLhausAdapter()
    with patch.object(settings, "ENABLE_URLHAUS", True):
        out = await adapter.execute(
            OSINTToolInput(
                input_type="url", value="https://malicious.com/payload.exe", user_confirmed=False
            )
        )
        assert out.status == "not_checked"
        assert "confirmation is required" in (out.error_message or "").lower()


@pytest.mark.asyncio
async def test_urlhaus_threat_found() -> None:
    adapter = URLhausAdapter()
    mock_payload = {
        "query_status": "ok",
        "urlhaus_reference": "https://urlhaus.abuse.ch/url/123456/",
        "url_status": "online",
        "threat": "malware_download",
        "tags": ["Mozi", "botnet", "elf"],
        "date_added": "2026-08-14 05:30:00 UTC",
        "reporter": "abuse_ch_bot",
    }

    with (
        patch.object(settings, "ENABLE_URLHAUS", True),
        patch(
            "httpx.AsyncClient.post",
            return_value=httpx.Response(status_code=200, json=mock_payload),
        ),
        patch("app.tools.adapters.urlhaus_adapter.get_osint_cached_response", return_value=None),
        patch("app.tools.adapters.urlhaus_adapter.set_osint_cached_response") as mock_set_cache,
    ):
        out = await adapter.execute(
            OSINTToolInput(
                input_type="url",
                value="https://example-malware-drop.com/bot.bin",
                user_confirmed=True,
            )
        )

        assert out.status == "success"
        assert len(out.evidence_items) == 1
        ev = out.evidence_items[0]
        assert ev.normalized_fields["threat_found"] is True
        assert ev.normalized_fields["threat_type"] == "malware_download"
        assert "Mozi" in ev.normalized_fields["tags"]
        assert mock_set_cache.call_count == 1


@pytest.mark.asyncio
async def test_urlhaus_no_results_clean() -> None:
    adapter = URLhausAdapter()
    mock_payload = {"query_status": "no_results"}

    with (
        patch.object(settings, "ENABLE_URLHAUS", True),
        patch(
            "httpx.AsyncClient.post",
            return_value=httpx.Response(status_code=200, json=mock_payload),
        ),
        patch("app.tools.adapters.urlhaus_adapter.get_osint_cached_response", return_value=None),
    ):
        out = await adapter.execute(
            OSINTToolInput(
                input_type="url", value="https://benign-standard-site.org/info", user_confirmed=True
            )
        )

        assert out.status == "success"
        assert len(out.evidence_items) == 1
        ev = out.evidence_items[0]
        assert ev.normalized_fields["threat_found"] is False


@pytest.mark.asyncio
async def test_urlhaus_rate_limit_429() -> None:
    adapter = URLhausAdapter()

    with (
        patch.object(settings, "ENABLE_URLHAUS", True),
        patch("httpx.AsyncClient.post", return_value=httpx.Response(status_code=429)),
        patch("app.tools.adapters.urlhaus_adapter.get_osint_cached_response", return_value=None),
    ):
        out = await adapter.execute(
            OSINTToolInput(input_type="url", value="https://test.com", user_confirmed=True)
        )
        assert out.status == "quota_exceeded"

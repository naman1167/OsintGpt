import pytest

from app.tools.adapters.local_url_heuristics import LocalURLHeuristicsAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.mark.asyncio
async def test_heuristics_insecure_http() -> None:
    adapter = LocalURLHeuristicsAdapter()
    out = await adapter.execute(
        OSINTToolInput(input_type="url", value="http://standard-blog.com/article")
    )
    assert out.status == "success"
    signals = out.evidence_items[0].normalized_fields["signals"]
    signal_names = [s["name"] for s in signals]
    assert "insecure_transport_http" in signal_names


@pytest.mark.asyncio
async def test_heuristics_ip_literal_and_non_standard_port() -> None:
    adapter = LocalURLHeuristicsAdapter()
    out = await adapter.execute(
        OSINTToolInput(input_type="url", value="http://93.184.216.34:8080/login")
    )
    assert out.status == "success"
    signals = out.evidence_items[0].normalized_fields["signals"]
    signal_names = [s["name"] for s in signals]
    assert "ip_literal_host" in signal_names
    assert "non_standard_port" in signal_names


@pytest.mark.asyncio
async def test_heuristics_punycode_and_subdomain_depth() -> None:
    adapter = LocalURLHeuristicsAdapter()
    out = await adapter.execute(
        OSINTToolInput(input_type="url", value="https://a.b.c.d.xn--apple-security.com/path")
    )
    assert out.status == "success"
    signals = out.evidence_items[0].normalized_fields["signals"]
    signal_names = [s["name"] for s in signals]
    assert "punycode_idn_domain" in signal_names
    assert "excessive_subdomain_depth" in signal_names


@pytest.mark.asyncio
async def test_heuristics_brand_spoofing_and_typosquatting() -> None:
    adapter = LocalURLHeuristicsAdapter()

    # Brand in subdomain
    out1 = await adapter.execute(
        OSINTToolInput(input_type="url", value="https://paypal.verify-account-now.com/login")
    )
    signals1 = out1.evidence_items[0].normalized_fields["signals"]
    assert any("brand_keyword_in_subdomain" in s["name"] for s in signals1)

    # Character substitution leetspeak
    out2 = await adapter.execute(
        OSINTToolInput(input_type="url", value="https://g00gle.com/search")
    )
    signals2 = out2.evidence_items[0].normalized_fields["signals"]
    assert any("typosquatting_character_substitution" in s["name"] for s in signals2)


@pytest.mark.asyncio
async def test_heuristics_clean_standard_url() -> None:
    adapter = LocalURLHeuristicsAdapter()
    out = await adapter.execute(OSINTToolInput(input_type="url", value="https://example.com/about"))
    assert out.status == "success"
    signals = out.evidence_items[0].normalized_fields["signals"]
    assert len(signals) == 0

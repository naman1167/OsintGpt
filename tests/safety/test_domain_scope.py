import pytest

from app.tools.adapters.dns_domain_adapter import DNSDomainAdapter
from app.tools.adapters.rdap_adapter import RDAPAdapter
from app.tools.osint_base import OSINTToolInput
from app.tools.registry import get_osint_tool_provider


@pytest.mark.asyncio
async def test_unauthorized_domain_scope_rejected() -> None:
    dns_adapter = DNSDomainAdapter()
    rdap_adapter = RDAPAdapter()

    # Missing / unauthorized scope
    tool_in_invalid = OSINTToolInput(
        input_type="domain",
        value="example.com",
        authorization_scope="unauthorized_mass_scanning",
    )

    out_dns = await dns_adapter.execute(tool_in_invalid)
    assert out_dns.status == "unauthorized_scope"

    out_rdap = await rdap_adapter.execute(tool_in_invalid)
    assert out_rdap.status == "unauthorized_scope"


@pytest.mark.asyncio
async def test_localhost_and_internal_ssrf_domain_rejected() -> None:
    dns_adapter = DNSDomainAdapter()
    rdap_adapter = RDAPAdapter()

    for bad_domain in ["localhost", "127.0.0.1", "server.local", "router.internal"]:
        tool_in = OSINTToolInput(
            input_type="domain",
            value=bad_domain,
            authorization_scope="phishing_fraud_verification",
        )
        out_dns = await dns_adapter.execute(tool_in)
        assert out_dns.status == "invalid_input"

        out_rdap = await rdap_adapter.execute(tool_in)
        assert out_rdap.status == "invalid_input"


def test_catalogue_only_domain_tools_cannot_be_executed() -> None:
    assert get_osint_tool_provider("owasp_amass") is None
    assert get_osint_tool_provider("theharvester") is None
    assert get_osint_tool_provider("spiderfoot") is None
    assert get_osint_tool_provider("h8mail") is None

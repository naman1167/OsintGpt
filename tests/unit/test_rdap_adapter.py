from unittest.mock import patch

import httpx
import pytest

from app.tools.adapters.rdap_adapter import RDAPAdapter
from app.tools.osint_base import OSINTToolInput


@pytest.mark.asyncio
async def test_rdap_success_and_pii_redaction() -> None:
    adapter = RDAPAdapter()

    mock_rdap_payload = {
        "objectClassName": "domain",
        "handle": "2336799_DOMAIN_COM-VRSN",
        "ldhName": "EXAMPLE.COM",
        "status": ["client delete prohibited", "client transfer prohibited"],
        "entities": [
            {
                "roles": ["registrar"],
                "vcardArray": [
                    "vcard",
                    [
                        ["version", {}, "text", "4.0"],
                        ["fn", {}, "text", "RESERVED-Internet Assigned Numbers Authority"],
                    ],
                ],
            },
            {
                # Personal Registrant info that MUST be redacted
                "roles": ["registrant"],
                "vcardArray": [
                    "vcard",
                    [
                        ["version", {}, "text", "4.0"],
                        ["fn", {}, "text", "John Doe PII Registrant"],
                        ["email", {}, "text", "johndoe@private-email.com"],
                    ],
                ],
            },
        ],
        "events": [
            {"eventAction": "registration", "eventDate": "1995-08-14T04:00:00Z"},
            {"eventAction": "last changed", "eventDate": "2024-08-14T07:01:38Z"},
            {"eventAction": "expiration", "eventDate": "2027-08-13T04:00:00Z"},
        ],
        "nameservers": [{"ldhName": "a.iana-servers.net"}, {"ldhName": "b.iana-servers.net"}],
    }

    with (
        patch(
            "httpx.AsyncClient.get",
            return_value=httpx.Response(status_code=200, json=mock_rdap_payload),
        ),
        patch("app.tools.adapters.rdap_adapter.get_cached_rdap", return_value=None),
        patch("app.tools.adapters.rdap_adapter.set_cached_rdap") as mock_set_cache,
    ):
        tool_in = OSINTToolInput(
            input_type="domain",
            value="example.com",
            authorization_scope="phishing_fraud_verification",
        )
        out = await adapter.execute(tool_in)

        assert out.status == "success"
        assert len(out.evidence_items) == 1
        ev = out.evidence_items[0]
        assert ev.normalized_fields["registrar"] == "RESERVED-Internet Assigned Numbers Authority"
        assert ev.normalized_fields["created_at"] == "1995-08-14T04:00:00Z"
        assert ev.normalized_fields["expires_at"] == "2027-08-13T04:00:00Z"

        # Verify personal registrant PII is NOT in normalized fields or raw data
        raw_text = str(ev.raw_data)
        assert "John Doe PII Registrant" not in raw_text
        assert "johndoe@private-email.com" not in raw_text
        assert mock_set_cache.call_count == 1


@pytest.mark.asyncio
async def test_rdap_404_not_found() -> None:
    adapter = RDAPAdapter()

    with (
        patch("httpx.AsyncClient.get", return_value=httpx.Response(status_code=404)),
        patch("app.tools.adapters.rdap_adapter.get_cached_rdap", return_value=None),
    ):
        tool_in = OSINTToolInput(
            input_type="domain",
            value="unregistered-domain-test-123456.com",
            authorization_scope="phishing_fraud_verification",
        )
        out = await adapter.execute(tool_in)

        assert out.status == "partial"
        assert "not found" in (out.error_message or "").lower()


@pytest.mark.asyncio
async def test_rdap_429_rate_limit() -> None:
    adapter = RDAPAdapter()

    with (
        patch("httpx.AsyncClient.get", return_value=httpx.Response(status_code=429)),
        patch("app.tools.adapters.rdap_adapter.get_cached_rdap", return_value=None),
    ):
        tool_in = OSINTToolInput(
            input_type="domain",
            value="example.com",
            authorization_scope="phishing_fraud_verification",
        )
        out = await adapter.execute(tool_in)

        assert out.status == "quota_exceeded"

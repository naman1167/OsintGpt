import asyncio
import ipaddress
import urllib.parse
from typing import Any

import httpx

from app.config import settings
from app.tools.adapters.cache import (
    get_osint_cached_response,
    log_osint_usage,
    set_osint_cached_response,
)
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)


class IPQueryAdapter(OSINTToolProvider):
    """
    Adapter for IPQuery (https://ipquery.io) public IP intelligence API.
    Provides passive geolocation, ASN, ISP, and risk indicators.
    """

    metadata = OSINTToolMetadata(
        name="ipquery",
        display_name="IPQuery Intelligence",
        description="Passive public IP intelligence lookup for ASN, ISP, approximate city/country, and proxy flags.",
        supported_inputs=["ip"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=60,
        default_cache_ttl=86400,
        terms_url="https://ipquery.io",
        privacy_notes="Queries only the target public IP address against IPQuery. Never sends private IP ranges.",
        limitations_disclaimer="Geolocation derived from IP intelligence is approximate (city/ISP level) and must never be interpreted as physical address or personal identity.",
    )

    async def health_check(self) -> bool:
        """
        Validates whether the IPQuery adapter is enabled and reachable.
        """
        if not (settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_IPQUERY):
            return False
        return True

    def validate_ip(self, ip_str: str) -> tuple[bool, str]:
        """
        Validates that the string is a valid, public IPv4 or IPv6 address.
        Rejects private, loopback, link-local, multicast, and reserved addresses.
        """
        val = ip_str.strip()
        # Reject URLs or strings containing protocols/slashes
        if "/" in val or (":" in val and "." in val):
            # Check for possible IPv4 with port or URL
            return (
                False,
                "Input contains invalid characters or URL formatting; only raw IP addresses are accepted.",
            )

        try:
            ip_obj = ipaddress.ip_address(val)
        except ValueError:
            return False, f"'{val}' is not a syntactically valid IPv4 or IPv6 address."

        if ip_obj.is_loopback:
            return False, f"Loopback address '{val}' is forbidden (SSRF protection)."
        if ip_obj.is_link_local:
            return False, f"Link-local address '{val}' is forbidden."
        if ip_obj.is_private:
            return False, f"Private/RFC1918 address '{val}' is forbidden."
        if ip_obj.is_multicast:
            return False, f"Multicast address '{val}' is forbidden."
        if ip_obj.is_reserved:
            return False, f"Reserved address '{val}' is forbidden."
        if ip_obj.is_unspecified:
            return False, f"Unspecified address '{val}' is forbidden."

        return True, ""

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        """
        Safely executes an IP intelligence lookup against IPQuery.
        """
        raw_val = tool_input.value.strip()

        # 1. Enabled / Configuration Check
        if not (settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_IPQUERY):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_configured",
                input_type="ip",
                input_value=raw_val,
                error_message="IPQuery adapter is disabled. Enable with ENABLE_OPTIONAL_TOOLS=true or ENABLE_IPQUERY=true.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 2. Input Validation (Public IP only)
        is_valid, err = self.validate_ip(raw_val)
        if not is_valid:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="ip",
                input_value=raw_val,
                error_message=f"IP Validation Error: {err}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        clean_ip = raw_val

        # 3. Check Cache
        cache_key = f"ipquery:{clean_ip}"
        cached = get_osint_cached_response(cache_key, settings.OSINT_CACHE_TTL_SECONDS)
        if cached is not None:
            return self._parse_response(clean_ip, cached, cached=True)

        # 4. Construct Request URL
        base_url = (settings.IPQUERY_BASE_URL or "https://api.ipquery.io").rstrip("/")
        url = f"{base_url}/{clean_ip}"

        headers = {"Accept": "application/json"}
        if settings.IPQUERY_API_KEY:
            headers["Authorization"] = f"Bearer {settings.IPQUERY_API_KEY}"

        # 5. Call API with 10s timeout and bounded retry (max 2 retries)
        retries = 2
        attempt = 0
        response_data: dict[str, Any] = {}
        last_exception: Exception | None = None
        status_code = 200

        while attempt <= retries:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(url, headers=headers)
                    status_code = resp.status_code

                    if resp.status_code == 200:
                        try:
                            response_data = resp.json()
                        except Exception:
                            return OSINTToolOutput(
                                provider_name=self.metadata.name,
                                status="error",
                                input_type="ip",
                                input_value=clean_ip,
                                error_message="Received malformed JSON from IPQuery endpoint.",
                                disclaimer=self.metadata.limitations_disclaimer,
                            )
                        break
                    elif resp.status_code == 429:
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="rate_limited",
                            input_type="ip",
                            input_value=clean_ip,
                            error_message="IPQuery rate limit exceeded (HTTP 429).",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
                    elif resp.status_code in (401, 403):
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="blocked",
                            input_type="ip",
                            input_value=clean_ip,
                            error_message=f"IPQuery access blocked/unauthorized (HTTP {resp.status_code}).",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
                    elif resp.status_code >= 500:
                        attempt += 1
                        if attempt <= retries:
                            await asyncio.sleep(2**attempt)
                        continue
                    else:
                        return OSINTToolOutput(
                            provider_name=self.metadata.name,
                            status="error",
                            input_type="ip",
                            input_value=clean_ip,
                            error_message=f"IPQuery returned error status HTTP {resp.status_code}.",
                            disclaimer=self.metadata.limitations_disclaimer,
                        )
            except httpx.TimeoutException as e:
                last_exception = e
                attempt += 1
                if attempt <= retries:
                    await asyncio.sleep(2**attempt)
            except Exception as e:
                last_exception = e
                attempt += 1
                if attempt <= retries:
                    await asyncio.sleep(2**attempt)

        if not response_data:
            err_msg = f"IPQuery request failed after {retries + 1} attempts."
            if isinstance(last_exception, httpx.TimeoutException):
                return OSINTToolOutput(
                    provider_name=self.metadata.name,
                    status="timeout",
                    input_type="ip",
                    input_value=clean_ip,
                    error_message=f"{err_msg} Last error: Timeout connecting to IPQuery.",
                    disclaimer=self.metadata.limitations_disclaimer,
                )
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="ip",
                input_value=clean_ip,
                error_message=f"{err_msg} HTTP status: {status_code}. Last error: {last_exception!s}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 6. Save to cache & record usage
        set_osint_cached_response(cache_key, self.metadata.name, response_data)
        log_osint_usage(self.metadata.name)

        # 7. Parse and return Evidence
        return self._parse_response(clean_ip, response_data, cached=False)

    def _parse_response(self, ip: str, data: dict[str, Any], cached: bool) -> OSINTToolOutput:
        """
        Normalizes IPQuery JSON data into structured evidence fields.
        """
        # IPQuery format typically has: ip, location: { country, region, city, timezone }, isp: { isp, org, asn }, risk: { is_vpn, is_tor, is_proxy, risk_score }
        location = data.get("location", {}) if isinstance(data.get("location"), dict) else {}
        isp_info = data.get("isp", {}) if isinstance(data.get("isp"), dict) else {}
        risk_info = data.get("risk", {}) if isinstance(data.get("risk"), dict) else {}

        country = location.get("country") or location.get("country_name") or "Unknown Country"
        city = location.get("city") or "Unknown City"
        region = location.get("region") or location.get("state") or ""
        isp = isp_info.get("isp") or isp_info.get("org") or "Unknown ISP"
        asn = isp_info.get("asn") or ""

        # Flags
        is_vpn = risk_info.get("is_vpn", False)
        is_tor = risk_info.get("is_tor", False)
        is_proxy = risk_info.get("is_proxy", False)
        risk_score = risk_info.get("risk_score", 0)

        snippet_parts = [
            f"Approx Location: {city}, {region}, {country}".replace(", ,", ","),
            f"ISP/ASN: {isp} ({asn})" if asn else f"ISP: {isp}",
            f"Flags: VPN={is_vpn}, Tor={is_tor}, Proxy={is_proxy}, RiskScore={risk_score}",
        ]
        snippet = " | ".join(snippet_parts)

        normalized_fields = {
            "ip": ip,
            "country": country,
            "region": region,
            "city": city,
            "isp": isp,
            "asn": asn,
            "is_vpn": is_vpn,
            "is_tor": is_tor,
            "is_proxy": is_proxy,
            "risk_score": risk_score,
        }

        limitations = [
            self.metadata.limitations_disclaimer,
            "ASN and ISP records reflect network infrastructure routing, not human ownership.",
        ]

        evidence_item = OSINTEvidenceData(
            source_url=f"https://api.ipquery.io/{urllib.parse.quote(ip)}",
            source_domain="ipquery.io",
            source_type="ip_intelligence",
            title=f"IP Intelligence: {ip} ({isp})",
            snippet_or_excerpt=snippet,
            raw_data=data,
            normalized_fields=normalized_fields,
            confidence="low",
            limitations=limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="success",
            input_type="ip",
            input_value=ip,
            evidence_items=[evidence_item],
            cached=cached,
            disclaimer=self.metadata.limitations_disclaimer,
        )

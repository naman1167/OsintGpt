import asyncio
from typing import Any

import httpx

from app.config import settings
from app.core.dns_cache import (
    get_cached_rdap,
    get_cached_rdap_bootstrap,
    set_cached_rdap,
    set_cached_rdap_bootstrap,
)
from app.core.domain_validation import extract_and_validate_domain
from app.tools.osint_base import (
    DomainLookupResult,
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

VALID_AUTH_SCOPES = {
    "owned_domain",
    "authorized_assessment",
    "phishing_fraud_verification",
    "training_lab",
}

# Fallback bootstrap mappings if IANA bootstrap fetch fails
DEFAULT_RDAP_SERVERS: dict[str, str] = {
    "com": "https://rdap.verisign.com/com/v1/",
    "net": "https://rdap.verisign.com/net/v1/",
    "org": "https://rdap.publicinterestregistry.org/rdap/",
    "info": "https://rdap.identitydigital.services/rdap/",
    "biz": "https://rdap.nic.biz/",
    "io": "https://rdap.nic.io/",
    "me": "https://rdap.nic.me/",
    "in": "https://rdap.registry.in/",
    "uk": "https://rdap.nominet.uk/",
    "de": "https://rdap.denic.de/",
    "ca": "https://rdap.ca.fury.ca/rdap/",
    "au": "https://rdap.auda.org.au/",
}


class RDAPAdapter(OSINTToolProvider):
    """
    Defensive RDAP domain registration lookup adapter using IANA bootstrap resolution.
    Extracts public registrar, status codes, and lifecycle timestamps while strictly
    redacting and discarding any personal registrant identity information.
    """

    metadata = OSINTToolMetadata(
        name="rdap",
        display_name="RDAP Domain Registration Intelligence",
        description="Public registration lifecycle (creation, expiration, registrar) via standardized RDAP protocol.",
        supported_inputs=["domain"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=60,
        default_cache_ttl=86400,
        terms_url="https://www.rfc-editor.org/rfc/rfc9082",
        privacy_notes="Queries authoritative public RDAP registry endpoints over HTTPS. Strictly redacts personal contact information.",
        limitations_disclaimer="RDAP data represents public registry lifecycle records. Personal registrant details are redacted. Does not prove malicious intent or individual identity.",
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        # 1. Authorization Scope Gate
        scope = tool_input.authorization_scope or "phishing_fraud_verification"
        if scope not in VALID_AUTH_SCOPES:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="unauthorized_scope",
                input_type="domain",
                input_value=raw_val,
                error_message=f"Invalid domain authorization scope '{scope}'. Allowed scopes: {', '.join(sorted(VALID_AUTH_SCOPES))}.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 2. Domain Validation & Normalization
        val_dom = extract_and_validate_domain(raw_val)
        if not val_dom.is_valid:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type="domain",
                input_value=raw_val,
                error_message=val_dom.error_reason or "Invalid domain input.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        registrable_domain = val_dom.registrable_domain
        tld = val_dom.tld.split(".")[-1]  # Get top-level TLD for bootstrap

        # 3. Check Cache
        cached_data = get_cached_rdap(registrable_domain, settings.SEARCH_CACHE_TTL)
        if cached_data is not None:
            return self._parse_rdap_data(
                val_dom.normalized_domain, registrable_domain, val_dom.tld, cached_data, cached=True
            )

        # 4. Resolve RDAP Authoritative Base URL via Bootstrap
        rdap_base = await self._get_rdap_base_url(tld)
        if not rdap_base:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="not_configured",
                input_type="domain",
                input_value=registrable_domain,
                error_message=f"No authoritative RDAP server registered for TLD '.{tld}'.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # 5. Query RDAP Server
        query_url = f"{rdap_base.rstrip('/')}/domain/{registrable_domain}"
        response_data, status_code, err_msg = await self._fetch_rdap(query_url)

        if status_code == 404:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="partial",
                input_type="domain",
                input_value=registrable_domain,
                error_message=f"Domain '{registrable_domain}' not found in registry (HTTP 404).",
                disclaimer=self.metadata.limitations_disclaimer,
            )
        elif status_code == 429:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="quota_exceeded",
                input_type="domain",
                input_value=registrable_domain,
                error_message="RDAP server rate limit exceeded (HTTP 429).",
                disclaimer=self.metadata.limitations_disclaimer,
            )
        elif response_data is None:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type="domain",
                input_value=registrable_domain,
                error_message=err_msg or f"RDAP query failed with HTTP {status_code}.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # Cache valid response
        set_cached_rdap(registrable_domain, response_data)

        return self._parse_rdap_data(
            val_dom.normalized_domain, registrable_domain, val_dom.tld, response_data, cached=False
        )

    async def _get_rdap_base_url(self, tld: str) -> str | None:
        """
        Retrieves authoritative RDAP server URL from IANA bootstrap or fallback registry.
        """
        bootstrap_data = get_cached_rdap_bootstrap(ttl_seconds=604800)
        if not bootstrap_data:
            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.get(settings.RDAP_BOOTSTRAP_URL)
                    if resp.status_code == 200:
                        bootstrap_data = resp.json()
                        if isinstance(bootstrap_data, dict):
                            set_cached_rdap_bootstrap(bootstrap_data)
            except Exception:
                bootstrap_data = None

        if isinstance(bootstrap_data, dict) and "services" in bootstrap_data:
            for service in bootstrap_data.get("services", []):
                if len(service) >= 2:
                    tld_list, url_list = service[0], service[1]
                    if tld.lower() in [t.lower() for t in tld_list] and url_list:
                        # Prefer https URL
                        for u in url_list:
                            if u.startswith("https://"):
                                return str(u)
                        return str(url_list[0])

        return DEFAULT_RDAP_SERVERS.get(tld.lower())

    async def _fetch_rdap(self, url: str) -> tuple[dict[str, Any] | None, int, str | None]:
        """
        Fetches RDAP JSON with timeout and retry handling.
        """
        retries = 2
        attempt = 0
        while attempt <= retries:
            try:
                async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                    resp = await client.get(
                        url, headers={"Accept": "application/rdap+json, application/json"}
                    )
                    if resp.status_code == 200:
                        try:
                            return resp.json(), 200, None
                        except Exception:
                            return None, 200, "Malformed JSON received from RDAP registry."
                    elif resp.status_code in (404, 429):
                        return None, resp.status_code, None
                    elif resp.status_code >= 500:
                        attempt += 1
                        if attempt <= retries:
                            await asyncio.sleep(1.5**attempt)
                        continue
                    else:
                        return (
                            None,
                            resp.status_code,
                            f"RDAP endpoint returned HTTP {resp.status_code}.",
                        )
            except httpx.TimeoutException:
                attempt += 1
                if attempt <= retries:
                    await asyncio.sleep(1.5**attempt)
            except Exception as e:
                return None, 500, f"Network error contacting RDAP endpoint: {e!s}"
        return None, 504, "RDAP request timed out after multiple attempts."

    def _parse_rdap_data(
        self,
        query_domain: str,
        registrable: str,
        tld: str,
        data: dict[str, Any],
        cached: bool,
    ) -> OSINTToolOutput:
        # Extract event dates
        reg_date: str | None = None
        update_date: str | None = None
        exp_date: str | None = None

        for event in data.get("events", []):
            if isinstance(event, dict):
                action = event.get("eventAction", "").lower()
                date_val = event.get("eventDate")
                if "registration" in action:
                    reg_date = date_val
                elif "last changed" in action or "update" in action:
                    update_date = date_val
                elif "expiration" in action:
                    exp_date = date_val

        # Extract Registrar Name (Strictly excluding personal registrant vcards)
        registrar_name: str | None = None
        for entity in data.get("entities", []):
            if isinstance(entity, dict):
                roles = [r.lower() for r in entity.get("roles", [])]
                if "registrar" in roles:
                    # Look for vcard fn (Formatted Name)
                    vcard = entity.get("vcardArray", [])
                    if len(vcard) >= 2 and isinstance(vcard[1], list):
                        for item in vcard[1]:
                            if isinstance(item, list) and len(item) >= 4 and item[0] == "fn":
                                registrar_name = str(item[3])
                                break
                    if not registrar_name and "handle" in entity:
                        registrar_name = str(entity["handle"])

        # Extract Statuses
        statuses = data.get("status", [])
        if not isinstance(statuses, list):
            statuses = []

        # Extract Nameservers
        nameservers = []
        for ns in data.get("nameservers", []):
            if isinstance(ns, dict) and "ldhName" in ns:
                nameservers.append(str(ns["ldhName"]).lower())

        snippet = (
            f"Domain: {registrable} | Registrar: {registrar_name or 'Unknown'} | "
            f"Created: {reg_date or 'N/A'} | Expires: {exp_date or 'N/A'} | Statuses: {len(statuses)}"
        )

        limitations = [
            self.metadata.limitations_disclaimer,
            "Registrant personal identities are withheld or redacted for privacy.",
            "Registration dates do not reflect continuous ownership across historical transfers.",
        ]

        domain_result = DomainLookupResult(
            original_input=query_domain,
            normalized_domain=query_domain,
            registrable_domain=registrable,
            tld=tld,
            ns_records=nameservers,
            rdap_status="active" if statuses else "unknown",
            registrar=registrar_name,
            registration_date=reg_date,
            update_date=update_date,
            expiration_date=exp_date,
            domain_statuses=statuses,
            source="rdap",
            provider=self.metadata.name,
            confidence="high" if reg_date or registrar_name else "low",
            limitations=limitations,
            status="success",
        )

        evidence_item = OSINTEvidenceData(
            source_url=f"rdap://{registrable}",
            source_domain="rdap.org",
            source_type="domain_registration",
            title=f"RDAP Registration: {registrable}",
            snippet_or_excerpt=snippet,
            raw_data=domain_result.model_dump(),
            normalized_fields={
                "domain": query_domain,
                "registrable_domain": registrable,
                "registrar": registrar_name,
                "created_at": reg_date,
                "updated_at": update_date,
                "expires_at": exp_date,
                "domain_statuses": statuses,
                "nameservers": nameservers,
            },
            confidence="high" if reg_date or registrar_name else "low",
            limitations=limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="success",
            input_type="domain",
            input_value=query_domain,
            evidence_items=[evidence_item],
            cached=cached,
            disclaimer=self.metadata.limitations_disclaimer,
        )

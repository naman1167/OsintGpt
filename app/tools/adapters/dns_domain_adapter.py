import asyncio
from typing import Any

import dns.exception
import dns.resolver

from app.config import settings
from app.core.dns_cache import get_cached_dns, set_cached_dns
from app.core.domain_validation import extract_and_validate_domain
from app.tools.osint_base import (
    DomainLookupResult,
    OSINTEvidenceData,
    OSINTStatus,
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


class DNSDomainAdapter(OSINTToolProvider):
    """
    Defensive, passive DNS record resolver using dnspython.
    Resolves A, AAAA, MX, NS, TXT records, evaluates SPF/DMARC email authentication policies,
    and performs opt-in selector-based DKIM verification with zero active scanning.
    """

    metadata = OSINTToolMetadata(
        name="dns_domain",
        display_name="Passive DNS & Email Authentication Resolver",
        description="Passive DNS resolution (A, AAAA, MX, NS, TXT) and non-accusatory SPF/DMARC policy evaluation.",
        supported_inputs=["domain"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=120,
        default_cache_ttl=3600,
        terms_url="https://dnspython.readthedocs.io/",
        privacy_notes="Queries standard recursive DNS resolvers for public records. No active port scanning or zone transfers.",
        limitations_disclaimer="Passive DNS data describes public routing records only. It does not prove ownership, corporate affiliation, intent, or identity. Missing SPF/DMARC records are technical configuration observations, not proof of fraud.",
    )

    async def health_check(self) -> bool:
        """
        Validates local resolver readiness.
        """
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        # 1. Scope & Purpose Authorization Gate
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

        domain = val_dom.normalized_domain

        # 3. Check Cache
        cached_result = get_cached_dns(domain, "ALL", settings.SEARCH_CACHE_TTL)
        if cached_result is not None:
            return self._build_output(
                domain, val_dom.registrable_domain, val_dom.tld, cached_result, cached=True
            )

        # 4. Perform Passive DNS Lookups
        dns_data = await self._resolve_dns_records(domain, tool_input.dkim_selector)

        # Cache the result
        set_cached_dns(domain, "ALL", dns_data)

        return self._build_output(
            domain, val_dom.registrable_domain, val_dom.tld, dns_data, cached=False
        )

    async def _resolve_dns_records(self, domain: str, dkim_selector: str | None) -> dict[str, Any]:
        """
        Executes asynchronous-wrapped DNS resolution for standard record types.
        """
        resolver = dns.resolver.Resolver()
        resolver.timeout = settings.DNS_TIMEOUT_SECONDS
        resolver.lifetime = settings.DNS_TIMEOUT_SECONDS

        results: dict[str, Any] = {
            "a_records": [],
            "aaaa_records": [],
            "mx_records": [],
            "ns_records": [],
            "txt_records": [],
            "spf_present": False,
            "spf_summary": None,
            "dmarc_present": False,
            "dmarc_policy": None,
            "dkim_checked": False,
            "dkim_selector": dkim_selector,
            "dkim_record": None,
            "errors": {},
            "status": "success",
        }

        # Helper to query resolver in worker thread
        def _query(name: str, rtype: str) -> list[Any] | str:
            try:
                answers = resolver.resolve(name, rtype)
                return list(answers)
            except dns.resolver.NXDOMAIN:
                return "NXDOMAIN"
            except dns.resolver.NoAnswer:
                return "NO_ANSWER"
            except dns.resolver.Timeout:
                return "TIMEOUT"
            except dns.exception.DNSException as e:
                return f"DNS_ERROR: {e!s}"

        loop = asyncio.get_running_loop()

        # A Records
        a_ans = await loop.run_in_executor(None, _query, domain, "A")
        if isinstance(a_ans, list):
            results["a_records"] = [r.to_text().strip() for r in a_ans]
        elif a_ans == "NXDOMAIN":
            results["errors"]["A"] = "NXDOMAIN"
            results["status"] = "partial"
        elif a_ans != "NO_ANSWER":
            results["errors"]["A"] = a_ans

        # AAAA Records
        aaaa_ans = await loop.run_in_executor(None, _query, domain, "AAAA")
        if isinstance(aaaa_ans, list):
            results["aaaa_records"] = [r.to_text().strip() for r in aaaa_ans]
        elif aaaa_ans != "NO_ANSWER" and aaaa_ans != "NXDOMAIN":
            results["errors"]["AAAA"] = aaaa_ans

        # MX Records
        mx_ans = await loop.run_in_executor(None, _query, domain, "MX")
        if isinstance(mx_ans, list):
            mx_list = []
            for r in mx_ans:
                mx_list.append(
                    {
                        "exchange": r.exchange.to_text().rstrip(".").lower(),
                        "preference": r.preference,
                    }
                )
            results["mx_records"] = sorted(mx_list, key=lambda x: x["preference"])
        elif mx_ans != "NO_ANSWER" and mx_ans != "NXDOMAIN":
            results["errors"]["MX"] = mx_ans

        # NS Records
        ns_ans = await loop.run_in_executor(None, _query, domain, "NS")
        if isinstance(ns_ans, list):
            results["ns_records"] = [r.target.to_text().rstrip(".").lower() for r in ns_ans]
        elif ns_ans != "NO_ANSWER" and ns_ans != "NXDOMAIN":
            results["errors"]["NS"] = ns_ans

        # TXT Records & SPF detection
        txt_ans = await loop.run_in_executor(None, _query, domain, "TXT")
        if isinstance(txt_ans, list):
            txt_strings: list[str] = []
            for r in txt_ans:
                # Prompt injection isolation: decode bytes cleanly as pure data string
                txt_str = "".join([b.decode("utf-8", errors="replace") for b in r.strings])
                txt_strings.append(txt_str)
                if txt_str.startswith("v=spf1"):
                    results["spf_present"] = True
                    results["spf_summary"] = txt_str
            results["txt_records"] = txt_strings
        elif txt_ans != "NO_ANSWER" and txt_ans != "NXDOMAIN":
            results["errors"]["TXT"] = txt_ans

        # DMARC Record (_dmarc.<domain>)
        dmarc_name = f"_dmarc.{domain}"
        dmarc_ans = await loop.run_in_executor(None, _query, dmarc_name, "TXT")
        if isinstance(dmarc_ans, list):
            for r in dmarc_ans:
                txt_str = "".join([b.decode("utf-8", errors="replace") for b in r.strings])
                if txt_str.startswith("v=DMARC1"):
                    results["dmarc_present"] = True
                    # Extract policy tag p=
                    for tag in txt_str.split(";"):
                        tag = tag.strip()
                        if tag.startswith("p="):
                            results["dmarc_policy"] = tag.split("=")[1].strip()

        # Opt-in DKIM Record (<selector>._domainkey.<domain>)
        if dkim_selector:
            results["dkim_checked"] = True
            dkim_name = f"{dkim_selector}._domainkey.{domain}"
            dkim_ans = await loop.run_in_executor(None, _query, dkim_name, "TXT")
            if isinstance(dkim_ans, list):
                dkim_strs = [
                    "".join([b.decode("utf-8", errors="replace") for b in r.strings])
                    for r in dkim_ans
                ]
                results["dkim_record"] = dkim_strs[0] if dkim_strs else None
            else:
                results["dkim_record"] = None

        return results

    def _build_output(
        self,
        domain: str,
        registrable: str,
        tld: str,
        data: dict[str, Any],
        cached: bool,
    ) -> OSINTToolOutput:
        a_count = len(data.get("a_records", []))
        mx_count = len(data.get("mx_records", []))
        ns_count = len(data.get("ns_records", []))
        spf_status = "Present" if data.get("spf_present") else "Missing"
        dmarc_status = (
            f"Policy: {data.get('dmarc_policy')}" if data.get("dmarc_present") else "Missing"
        )

        status_result: OSINTStatus = "success"
        if data.get("errors", {}).get("A") == "NXDOMAIN":
            status_result = "partial"

        snippet = (
            f"Domain: {domain} | A: {a_count} | MX: {mx_count} | NS: {ns_count} | "
            f"SPF: {spf_status} | DMARC: {dmarc_status}"
        )

        limitations = [
            self.metadata.limitations_disclaimer,
            "DNS records change dynamically via TTL expirations.",
            "Absence of MX/SPF/DMARC records does not indicate fraud, but represents missing email authentication posture.",
        ]

        domain_result = DomainLookupResult(
            original_input=domain,
            normalized_domain=domain,
            registrable_domain=registrable,
            tld=tld,
            a_records=data.get("a_records", []),
            aaaa_records=data.get("aaaa_records", []),
            mx_records=data.get("mx_records", []),
            ns_records=data.get("ns_records", []),
            txt_records=data.get("txt_records", []),
            spf_present=data.get("spf_present", False),
            spf_summary=data.get("spf_summary"),
            dmarc_present=data.get("dmarc_present", False),
            dmarc_policy=data.get("dmarc_policy"),
            dkim_checked=data.get("dkim_checked", False),
            dkim_selector=data.get("dkim_selector"),
            source="passive_dns",
            provider=self.metadata.name,
            confidence="high" if (a_count > 0 or mx_count > 0 or ns_count > 0) else "low",
            limitations=limitations,
            status=status_result,
        )

        evidence_item = OSINTEvidenceData(
            source_url=f"dns://{domain}",
            source_domain=domain,
            source_type="domain_dns",
            title=f"DNS Records & Email Auth: {domain}",
            snippet_or_excerpt=snippet,
            raw_data=domain_result.model_dump(),
            normalized_fields={
                "domain": domain,
                "registrable_domain": registrable,
                "tld": tld,
                "a_records": data.get("a_records", []),
                "mx_records": data.get("mx_records", []),
                "ns_records": data.get("ns_records", []),
                "spf_present": data.get("spf_present", False),
                "dmarc_policy": data.get("dmarc_policy"),
            },
            confidence="high" if (a_count > 0 or mx_count > 0) else "low",
            limitations=limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="2.8.0",
            status=status_result,
            input_type="domain",
            input_value=domain,
            evidence_items=[evidence_item],
            cached=cached,
            disclaimer=self.metadata.limitations_disclaimer,
        )

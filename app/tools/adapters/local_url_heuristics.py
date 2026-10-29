import re

from app.core.url_validation import validate_and_normalize_url
from app.tools.adapters.url_threat_base import URLHeuristicResult, URLHeuristicSignal
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

COMMON_BRAND_TARGETS = [
    "paypal",
    "google",
    "microsoft",
    "apple",
    "amazon",
    "netflix",
    "facebook",
    "instagram",
    "chase",
    "wellsfargo",
    "bankofamerica",
    "binance",
    "coinbase",
    "metamask",
    "whatsapp",
    "telegram",
]

LOOKALIKE_REPLACEMENTS = {"0": "o", "1": "l", "vv": "w", "rn": "m", "cl": "d"}


class LocalURLHeuristicsAdapter(OSINTToolProvider):
    """
    Defensive local rule-based URL and domain heuristic analyzer.
    Evaluates transport security, encoding, IDN/Punycode, structural depth,
    and lookalike patterns locally with zero network requests.
    """

    metadata = OSINTToolMetadata(
        name="local_url_heuristics",
        display_name="Local URL & Link Heuristic Analyzer",
        description="Local rule-based analysis of URL transport security, Punycode, IP literals, subdomains, and lookalike patterns.",
        supported_inputs=["url", "domain"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=120,
        default_cache_ttl=86400,
        terms_url="https://github.com/phishdetect/phishdetect",
        privacy_notes="100% local analysis. Zero data transmitted externally.",
        limitations_disclaimer="Local heuristics evaluate structural and formatting characteristics. They represent technical signals only and do not constitute a final verdict of maliciousness.",
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        # Validate URL syntax
        val = validate_and_normalize_url(raw_val, check_dns_rebinding=False)
        if not val.is_valid:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message=val.error_reason or "Invalid URL input for heuristic analysis.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        signals: list[URLHeuristicSignal] = []

        # 1. Transport Security (HTTP vs HTTPS)
        if val.scheme == "http":
            signals.append(
                URLHeuristicSignal(
                    name="insecure_transport_http",
                    severity="warning",
                    description="URL uses unencrypted plaintext HTTP protocol rather than HTTPS.",
                )
            )

        # 2. IP-Literal Hostname
        if val.is_ip_literal:
            signals.append(
                URLHeuristicSignal(
                    name="ip_literal_host",
                    severity="warning",
                    description=f"Hostname '{val.host}' is a direct IP literal rather than a registered domain name.",
                )
            )

        # 3. Punycode / IDN Domain
        is_puny = "xn--" in val.host
        if is_puny or any(ord(c) > 127 for c in val.host):
            signals.append(
                URLHeuristicSignal(
                    name="punycode_idn_domain",
                    severity="warning",
                    description=f"Hostname contains internationalized Punycode or non-ASCII characters ('{val.host}').",
                )
            )

        # 4. Excessive Subdomain Depth
        labels = val.host.split(".")
        if len(labels) > 4:
            signals.append(
                URLHeuristicSignal(
                    name="excessive_subdomain_depth",
                    severity="warning",
                    description=f"Hostname contains {len(labels)} nested subdomains ('{val.host}').",
                )
            )

        # 5. Non-Standard Port
        if val.port not in (80, 443):
            signals.append(
                URLHeuristicSignal(
                    name="non_standard_port",
                    severity="warning",
                    description=f"URL specifies a non-standard service port ({val.port}).",
                )
            )

        # 6. Excessive URL Length
        if len(val.normalized_url) > 150:
            signals.append(
                URLHeuristicSignal(
                    name="excessive_url_length",
                    severity="info",
                    description=f"URL length ({len(val.normalized_url)} chars) is unusually long.",
                )
            )

        # 7. Suspicious Percent Encoding in Path/Query
        if re.search(r"%[0-9a-fA-F]{2}%[0-9a-fA-F]{2}", val.normalized_url):
            signals.append(
                URLHeuristicSignal(
                    name="dense_percent_encoding",
                    severity="info",
                    description="URL path or parameters contain dense percent-encoded byte sequences.",
                )
            )

        # 8. Brand Lookalike / Typosquatting Heuristic
        cleaned_host = val.host.lower()
        for brand in COMMON_BRAND_TARGETS:
            if (
                brand in cleaned_host
                and not cleaned_host.endswith(f".{brand}.com")
                and cleaned_host != f"{brand}.com"
            ):
                signals.append(
                    URLHeuristicSignal(
                        name="brand_keyword_in_subdomain",
                        severity="suspicious",
                        description=f"Hostname embeds known brand name '{brand}' in an unverified domain hierarchy ('{val.host}').",
                    )
                )
                break

        # Lookalike leetspeak replacements
        simplified_host = cleaned_host
        for k, v in LOOKALIKE_REPLACEMENTS.items():
            simplified_host = simplified_host.replace(k, v)
        for brand in COMMON_BRAND_TARGETS:
            if brand in simplified_host and brand not in cleaned_host:
                signals.append(
                    URLHeuristicSignal(
                        name="typosquatting_character_substitution",
                        severity="suspicious",
                        description=f"Hostname appears to use character substitution lookalikes for brand '{brand}'.",
                    )
                )
                break

        limitations = [
            self.metadata.limitations_disclaimer,
            "Heuristic rules identify syntax patterns only; legitimate services may trigger warnings.",
        ]

        heur_res = URLHeuristicResult(
            original_url=raw_val,
            normalized_url=val.normalized_url,
            scheme=val.scheme,
            host=val.host,
            port=val.port,
            is_ip_literal=val.is_ip_literal,
            is_punycode=is_puny,
            signals=signals,
            confidence="medium" if signals else "low",
            limitations=limitations,
            status="success",
        )

        signal_summary = f"{len(signals)} signal(s) flagged: " + (
            ", ".join([s.name for s in signals]) if signals else "Clean structure"
        )
        snippet = f"URL: {val.normalized_url} | Signals: {signal_summary}"

        ev = OSINTEvidenceData(
            source_url=val.normalized_url,
            source_domain=val.host,
            source_type="url_heuristics",
            title=f"URL Heuristics: {val.host}",
            snippet_or_excerpt=snippet,
            raw_data=heur_res.model_dump(),
            normalized_fields={
                "url": val.normalized_url,
                "scheme": val.scheme,
                "host": val.host,
                "port": val.port,
                "signal_count": len(signals),
                "signals": [s.model_dump() for s in signals],
            },
            confidence="medium" if signals else "low",
            limitations=limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="success",
            input_type=tool_input.input_type,
            input_value=raw_val,
            evidence_items=[ev],
            cached=False,
            disclaimer=self.metadata.limitations_disclaimer,
        )

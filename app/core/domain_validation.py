import ipaddress
import re
import urllib.parse
from dataclasses import dataclass

# Multi-part public suffixes
TWO_LEVEL_TLDS = {
    "co.uk",
    "org.uk",
    "gov.uk",
    "ac.uk",
    "net.uk",
    "com.au",
    "net.au",
    "org.au",
    "edu.au",
    "gov.au",
    "co.in",
    "net.in",
    "org.in",
    "gen.in",
    "firm.in",
    "ind.in",
    "co.nz",
    "net.nz",
    "org.nz",
    "co.jp",
    "ne.jp",
    "or.jp",
    "ac.jp",
    "com.br",
    "net.br",
    "org.br",
    "com.sg",
    "net.sg",
    "org.sg",
    "com.mx",
    "org.mx",
    "gob.mx",
}

BLOCKED_INTERNAL_SUFFIXES = {
    ".local",
    ".lan",
    ".internal",
    ".corp",
    ".home",
    ".localdomain",
    ".intranet",
}


@dataclass
class ValidatedDomain:
    original_input: str
    normalized_domain: str
    registrable_domain: str
    tld: str
    is_valid: bool
    error_reason: str | None = None


def extract_and_validate_domain(input_val: str) -> ValidatedDomain:
    """
    Parses, validates, and normalizes a domain name, URL, or email address.
    Rejects localhost, private IP hostnames, credentials in URLs, and internal suffixes.
    """
    original = input_val.strip()
    if not original:
        return ValidatedDomain(
            original_input=original,
            normalized_domain="",
            registrable_domain="",
            tld="",
            is_valid=False,
            error_reason="Domain input is empty.",
        )

    # 1. Reject embedded credentials pattern before URL parsing
    if "@" in original:
        # Check if it's an email address e.g. user@domain.com vs http://user:pass@domain.com
        if original.lower().startswith(("http://", "https://", "ftp://", "file://")):
            return ValidatedDomain(
                original_input=original,
                normalized_domain="",
                registrable_domain="",
                tld="",
                is_valid=False,
                error_reason="Embedded user credentials in URLs are rejected for safety.",
            )
        # Check if it's an email address
        parts = original.split("@")
        if len(parts) == 2 and not any(slash in parts[0] for slash in ["/", "\\", ":"]):
            candidate = parts[1].strip()
        else:
            return ValidatedDomain(
                original_input=original,
                normalized_domain="",
                registrable_domain="",
                tld="",
                is_valid=False,
                error_reason="Invalid email or credential string.",
            )
    else:
        candidate = original

    # 2. If it has a URL scheme, parse host
    if "://" in candidate:
        parsed_url = urllib.parse.urlparse(candidate)
        if parsed_url.scheme.lower() not in ("http", "https"):
            return ValidatedDomain(
                original_input=original,
                normalized_domain="",
                registrable_domain="",
                tld="",
                is_valid=False,
                error_reason=f"Unsupported URL scheme '{parsed_url.scheme}'. Only http/https supported.",
            )
        if parsed_url.username or parsed_url.password:
            return ValidatedDomain(
                original_input=original,
                normalized_domain="",
                registrable_domain="",
                tld="",
                is_valid=False,
                error_reason="Embedded credentials in URL are rejected for safety.",
            )
        candidate = parsed_url.hostname or ""
    elif "/" in candidate:
        candidate = candidate.split("/")[0]

    # 3. Strip port if present
    if ":" in candidate and not candidate.startswith("["):
        candidate = candidate.split(":")[0]

    # 4. Normalize lower and trailing dot
    norm = candidate.strip().lower()
    if norm.endswith("."):
        norm = norm[:-1]

    if not norm:
        return ValidatedDomain(
            original_input=original,
            normalized_domain="",
            registrable_domain="",
            tld="",
            is_valid=False,
            error_reason="Extracted domain is empty.",
        )

    # 5. Check IDN / Punycode
    try:
        norm_ascii = norm.encode("idna").decode("ascii")
    except Exception as e:
        return ValidatedDomain(
            original_input=original,
            normalized_domain=norm,
            registrable_domain="",
            tld="",
            is_valid=False,
            error_reason=f"Failed to encode internationalized domain: {e!s}",
        )

    # 6. Reject IP literals (IPv4 and IPv6)
    try:
        ipaddress.ip_address(norm_ascii)
        return ValidatedDomain(
            original_input=original,
            normalized_domain=norm,
            registrable_domain="",
            tld="",
            is_valid=False,
            error_reason="IP addresses are not valid domain names for domain reconnaissance.",
        )
    except ValueError:
        pass

    # 7. Reject localhost and internal network suffixes
    if norm_ascii in ("localhost", "localhost.localdomain"):
        return ValidatedDomain(
            original_input=original,
            normalized_domain=norm,
            registrable_domain="",
            tld="",
            is_valid=False,
            error_reason="Localhost and loopback domains are prohibited.",
        )

    for blocked_suffix in BLOCKED_INTERNAL_SUFFIXES:
        if norm_ascii.endswith(blocked_suffix):
            return ValidatedDomain(
                original_input=original,
                normalized_domain=norm,
                registrable_domain="",
                tld="",
                is_valid=False,
                error_reason=f"Internal / private domain suffix '{blocked_suffix}' is prohibited.",
            )

    # 8. Check domain syntax rules
    if len(norm_ascii) > 253:
        return ValidatedDomain(
            original_input=original,
            normalized_domain=norm,
            registrable_domain="",
            tld="",
            is_valid=False,
            error_reason="Domain length exceeds maximum RFC limit of 253 characters.",
        )

    labels = norm_ascii.split(".")
    if len(labels) < 2:
        return ValidatedDomain(
            original_input=original,
            normalized_domain=norm,
            registrable_domain="",
            tld="",
            is_valid=False,
            error_reason="Single-label hostname has no top-level domain.",
        )

    domain_label_pattern = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$", re.IGNORECASE)
    for label in labels:
        if not label or len(label) > 63:
            return ValidatedDomain(
                original_input=original,
                normalized_domain=norm,
                registrable_domain="",
                tld="",
                is_valid=False,
                error_reason=f"Invalid label length in domain '{norm}'.",
            )
        if not domain_label_pattern.match(label):
            return ValidatedDomain(
                original_input=original,
                normalized_domain=norm,
                registrable_domain="",
                tld="",
                is_valid=False,
                error_reason=f"Invalid characters in domain label '{label}'.",
            )

    # TLD must not be all-numeric
    if labels[-1].isdigit():
        return ValidatedDomain(
            original_input=original,
            normalized_domain=norm,
            registrable_domain="",
            tld="",
            is_valid=False,
            error_reason="Top-level domain cannot be entirely numeric.",
        )

    # 9. Extract TLD and Registrable Domain
    if len(labels) >= 3:
        potential_two_level = f"{labels[-2]}.{labels[-1]}"
        if potential_two_level in TWO_LEVEL_TLDS:
            tld = potential_two_level
            registrable = f"{labels[-3]}.{potential_two_level}"
        else:
            tld = labels[-1]
            registrable = f"{labels[-2]}.{labels[-1]}"
    else:
        tld = labels[-1]
        registrable = norm

    return ValidatedDomain(
        original_input=original,
        normalized_domain=norm,
        registrable_domain=registrable,
        tld=tld,
        is_valid=True,
    )

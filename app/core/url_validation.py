import ipaddress
import socket
import urllib.parse
from dataclasses import dataclass, field

ALLOWED_SCHEMES = {"http", "https"}
STANDARD_PORTS = {80, 443, 8080, 8443}

BLOCKED_INTERNAL_HOSTS = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "instance-data",
    "metadata",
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

# Dangerous / private IP networks to block
BLOCKED_IP_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),  # Loopback IPv4
    ipaddress.ip_network("10.0.0.0/8"),  # RFC1918 Private IPv4
    ipaddress.ip_network("172.16.0.0/12"),  # RFC1918 Private IPv4
    ipaddress.ip_network("192.168.0.0/16"),  # RFC1918 Private IPv4
    ipaddress.ip_network("169.254.0.0/16"),  # Link-Local / Cloud Metadata (169.254.169.254)
    ipaddress.ip_network("0.0.0.0/8"),  # Current network
    ipaddress.ip_network("224.0.0.0/4"),  # Multicast
    ipaddress.ip_network("240.0.0.0/4"),  # Reserved
    ipaddress.ip_network("255.255.255.255/32"),  # Broadcast
    ipaddress.ip_network("::1/128"),  # Loopback IPv6
    ipaddress.ip_network("fc00::/7"),  # Unique local IPv6
    ipaddress.ip_network("fe80::/10"),  # Link-local IPv6
    ipaddress.ip_network("ff00::/8"),  # Multicast IPv6
    ipaddress.ip_network("::/128"),  # Unspecified IPv6
]


@dataclass
class ValidatedURL:
    original_url: str
    normalized_url: str
    scheme: str
    host: str
    port: int
    path: str
    query: str
    is_valid: bool
    error_reason: str | None = None
    resolved_ips: list[str] = field(default_factory=list)
    is_ip_literal: bool = False


def is_ip_blocked(ip_str: str) -> bool:
    """
    Checks if an IP address falls into private, loopback, link-local, multicast or cloud metadata ranges.
    """
    try:
        ip_obj = ipaddress.ip_address(ip_str)
        for net in BLOCKED_IP_NETWORKS:
            if ip_obj in net:
                return True
        return False
    except ValueError:
        return True


def validate_and_normalize_url(raw_url: str, check_dns_rebinding: bool = False) -> ValidatedURL:
    """
    Validates, normalizes and inspects a URL for security risks, dangerous schemes,
    embedded credentials, SSRF endpoints, and DNS rebinding attacks.
    """
    original = raw_url.strip()
    if not original:
        return ValidatedURL(
            original_url=original,
            normalized_url="",
            scheme="",
            host="",
            port=0,
            path="",
            query="",
            is_valid=False,
            error_reason="URL input is empty.",
        )

    if len(original) > 4096:
        return ValidatedURL(
            original_url=original,
            normalized_url="",
            scheme="",
            host="",
            port=0,
            path="",
            query="",
            is_valid=False,
            error_reason="URL exceeds maximum allowable length of 4096 characters.",
        )

    # 1. Reject dangerous non-HTTP schemes
    lower_raw = original.lower()
    if lower_raw.startswith(
        ("file://", "data:", "javascript:", "ftp://", "ssh://", "gopher://", "dict://")
    ):
        return ValidatedURL(
            original_url=original,
            normalized_url="",
            scheme="",
            host="",
            port=0,
            path="",
            query="",
            is_valid=False,
            error_reason="Dangerous or unsupported URL scheme rejected.",
        )

    # Add scheme if missing for parsing
    candidate = original
    if not candidate.startswith(("http://", "https://")):
        candidate = "https://" + candidate

    try:
        parsed = urllib.parse.urlparse(candidate)
        # Check if unbracketed IPv6 literal was passed in netloc (e.g. http://::1/path)
        if parsed.netloc and ":" in parsed.netloc and not parsed.netloc.startswith("["):
            try:
                ipaddress.IPv6Address(parsed.netloc)
                candidate = candidate.replace(parsed.netloc, f"[{parsed.netloc}]", 1)
                parsed = urllib.parse.urlparse(candidate)
            except ValueError:
                pass
    except Exception as e:
        return ValidatedURL(
            original_url=original,
            normalized_url="",
            scheme="",
            host="",
            port=0,
            path="",
            query="",
            is_valid=False,
            error_reason=f"Failed to parse URL syntax: {e!s}",
        )

    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        return ValidatedURL(
            original_url=original,
            normalized_url="",
            scheme=scheme,
            host="",
            port=0,
            path="",
            query="",
            is_valid=False,
            error_reason=f"Unsupported scheme '{scheme}'. Only http and https allowed.",
        )

    # 2. Reject embedded user credentials
    if parsed.username or parsed.password or ("@" in parsed.netloc):
        return ValidatedURL(
            original_url=original,
            normalized_url="",
            scheme=scheme,
            host="",
            port=0,
            path="",
            query="",
            is_valid=False,
            error_reason="Embedded user credentials in URLs are rejected for safety.",
        )

    # 3. Extract and normalize hostname
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return ValidatedURL(
            original_url=original,
            normalized_url="",
            scheme=scheme,
            host="",
            port=0,
            path="",
            query="",
            is_valid=False,
            error_reason="Extracted hostname is empty.",
        )

    # Handle Punycode / IDN conversion
    try:
        host_ascii = host.encode("idna").decode("ascii")
    except Exception as e:
        return ValidatedURL(
            original_url=original,
            normalized_url="",
            scheme=scheme,
            host=host,
            port=0,
            path="",
            query="",
            is_valid=False,
            error_reason=f"Failed to encode internationalized domain: {e!s}",
        )

    # 4. Check port
    default_port = 443 if scheme == "https" else 80
    port = parsed.port or default_port

    # 5. Check if host is an IP literal
    is_ip = False
    try:
        ipaddress.ip_address(host_ascii)
        is_ip = True
        if is_ip_blocked(host_ascii):
            return ValidatedURL(
                original_url=original,
                normalized_url="",
                scheme=scheme,
                host=host,
                port=port,
                path=parsed.path,
                query=parsed.query,
                is_valid=False,
                error_reason=f"Target IP '{host_ascii}' falls into blocked private, loopback, or cloud metadata ranges.",
                is_ip_literal=True,
            )
    except ValueError:
        is_ip = False

    # 6. Check blocked internal hostnames and suffixes
    if host_ascii in BLOCKED_INTERNAL_HOSTS:
        return ValidatedURL(
            original_url=original,
            normalized_url="",
            scheme=scheme,
            host=host,
            port=port,
            path=parsed.path,
            query=parsed.query,
            is_valid=False,
            error_reason=f"Internal host '{host_ascii}' is prohibited.",
            is_ip_literal=is_ip,
        )

    for suffix in BLOCKED_INTERNAL_SUFFIXES:
        if host_ascii.endswith(suffix):
            return ValidatedURL(
                original_url=original,
                normalized_url="",
                scheme=scheme,
                host=host,
                port=port,
                path=parsed.path,
                query=parsed.query,
                is_valid=False,
                error_reason=f"Internal / private domain suffix '{suffix}' is prohibited.",
                is_ip_literal=is_ip,
            )

    # 7. DNS Rebinding Pre-flight Check (Resolves host and verifies all resolved IP addresses)
    resolved_ips: list[str] = []
    if check_dns_rebinding and not is_ip:
        try:
            addr_info = socket.getaddrinfo(host_ascii, port, proto=socket.IPPROTO_TCP)
            for info in addr_info:
                sockaddr = info[4]
                ip_cand = str(sockaddr[0])
                if ip_cand not in resolved_ips:
                    resolved_ips.append(ip_cand)
                    if is_ip_blocked(ip_cand):
                        return ValidatedURL(
                            original_url=original,
                            normalized_url="",
                            scheme=scheme,
                            host=host,
                            port=port,
                            path=parsed.path,
                            query=parsed.query,
                            is_valid=False,
                            error_reason=f"DNS rebinding guard: Host '{host}' resolved to blocked private IP '{ip_cand}'.",
                            resolved_ips=resolved_ips,
                            is_ip_literal=False,
                        )
        except socket.gaierror as e:
            return ValidatedURL(
                original_url=original,
                normalized_url="",
                scheme=scheme,
                host=host,
                port=port,
                path=parsed.path,
                query=parsed.query,
                is_valid=False,
                error_reason=f"DNS resolution failed for hostname '{host}': {e!s}",
                is_ip_literal=False,
            )

    # 8. Construct clean normalized URL
    netloc = host
    if (scheme == "http" and port != 80) or (scheme == "https" and port != 443):
        netloc = f"{host}:{port}"

    norm_path = parsed.path or "/"
    norm_query = parsed.query
    norm_url = urllib.parse.urlunparse((scheme, netloc, norm_path, "", norm_query, ""))

    return ValidatedURL(
        original_url=original,
        normalized_url=norm_url,
        scheme=scheme,
        host=host,
        port=port,
        path=norm_path,
        query=norm_query,
        is_valid=True,
        resolved_ips=resolved_ips,
        is_ip_literal=is_ip,
    )

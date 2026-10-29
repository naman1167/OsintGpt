"""
OpenTrace Local — SSRF & Private Network Request Blocker.

Blocks queries targeting localhost, RFC1918 private IP ranges,
link-local addresses, and cloud metadata services (169.254.169.254).
"""

from __future__ import annotations

import ipaddress
import urllib.parse

# Blocked IP networks
BLOCKED_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),  # Loopback
    ipaddress.ip_network("10.0.0.0/8"),  # RFC1918 Private
    ipaddress.ip_network("172.16.0.0/12"),  # RFC1918 Private
    ipaddress.ip_network("192.168.0.0/16"),  # RFC1918 Private
    ipaddress.ip_network("169.254.0.0/16"),  # Link-Local & Cloud Metadata (169.254.169.254)
    ipaddress.ip_network("0.0.0.0/8"),  # Current network
    ipaddress.ip_network("::1/128"),  # IPv6 Loopback
    ipaddress.ip_network("fc00::/7"),  # IPv6 Unique Local
    ipaddress.ip_network("fe80::/10"),  # IPv6 Link-Local
]

BLOCKED_HOSTNAMES = {"localhost", "metadata.google.internal", "instance-data"}


class SSRFSecurityError(Exception):
    """Raised when an outbound URL targets a prohibited private or internal network."""


def is_ip_blocked(ip_str: str) -> bool:
    """Checks if an IPv4 or IPv6 address belongs to any blocked network."""
    try:
        ip = ipaddress.ip_address(ip_str.strip())
        return any(ip in net for net in BLOCKED_NETWORKS)
    except ValueError:
        return False


def validate_outbound_url(url: str) -> str:
    """
    Validates that a URL is a safe public web destination.
    Rejects dangerous schemes (file://, gopher://, etc.) and private/cloud IP targets.
    """
    cleaned = url.strip()
    if not cleaned:
        raise SSRFSecurityError("Target URL cannot be empty.")

    parsed = urllib.parse.urlparse(cleaned)
    scheme = parsed.scheme.lower()

    if scheme not in ("http", "https"):
        raise SSRFSecurityError(
            f"Prohibited URL scheme '{scheme}'. Only HTTP and HTTPS are permitted."
        )

    hostname = parsed.hostname
    if not hostname:
        raise SSRFSecurityError("Invalid URL: missing hostname.")

    hostname_lower = hostname.lower()
    if hostname_lower in BLOCKED_HOSTNAMES or hostname_lower.endswith(".local"):
        raise SSRFSecurityError(
            f"Target hostname '{hostname}' resolves to a local or internal domain."
        )

    # Check direct IP literals
    if is_ip_blocked(hostname_lower):
        raise SSRFSecurityError(
            f"Target address '{hostname}' is a prohibited private or link-local IP."
        )

    # Prevent embedded credentials in URL (e.g. https://user:pass@domain.com)
    if parsed.username or parsed.password:
        raise SSRFSecurityError("URLs containing embedded credentials are strictly prohibited.")

    return cleaned


def is_ssrf_safe(url: str) -> bool:
    """Returns True if the URL passes outbound SSRF validation, False otherwise."""
    try:
        validate_outbound_url(url)
        return True
    except (SSRFSecurityError, Exception):
        return False

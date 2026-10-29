import ipaddress
import socket
from urllib.parse import urlparse


def is_safe_url(url: str) -> bool:
    """
    Validates a URL to prevent Server-Side Request Forgery (SSRF).
    - Checks that the scheme is http or https.
    - Resolves the hostname to all associated IP addresses.
    - Rejects loopback, link-local, private (RFC 1918), multicast, and reserved IPs.
    - Rejects internal hostnames (localhost, *.local, *.lan, *.internal).
    """
    if not url:
        return False

    try:
        parsed = urlparse(url)
        scheme = parsed.scheme.lower()
        if scheme not in ("http", "https"):
            return False

        hostname = parsed.hostname
        if not hostname:
            return False

        hostname_lower = hostname.lower().strip()

        # Block known local hostnames directly
        if hostname_lower in ("localhost", "localhost.localdomain"):
            return False
        if hostname_lower.endswith((".local", ".lan", ".internal")):
            return False

        # Resolve hostname to check all destination IPs
        try:
            addr_info = socket.getaddrinfo(hostname, None)
        except socket.gaierror:
            return False

        for _family, _socktype, _proto, _canonname, sockaddr in addr_info:
            ip_str = sockaddr[0]

            try:
                ip = ipaddress.ip_address(ip_str)
                if (
                    ip.is_loopback
                    or ip.is_private
                    or ip.is_link_local
                    or ip.is_multicast
                    or ip.is_reserved
                    or ip.is_unspecified
                ):
                    return False
            except ValueError:
                # If we fail to parse the IP, fail-safe by blocking it
                return False

        return True
    except Exception:
        return False

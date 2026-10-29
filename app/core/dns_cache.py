from typing import Any

from app.tools.adapters.cache import get_osint_cached_response, set_osint_cached_response

DEFAULT_DNS_CACHE_TTL = 3600  # 1 hour
DEFAULT_RDAP_CACHE_TTL = 86400  # 24 hours
DEFAULT_BOOTSTRAP_CACHE_TTL = 604800  # 7 days


def get_cached_dns(
    domain: str, record_type: str, ttl_seconds: int = DEFAULT_DNS_CACHE_TTL
) -> dict[str, Any] | None:
    cache_key = f"dns:{domain.lower()}:{record_type.upper()}"
    return get_osint_cached_response(cache_key, ttl_seconds)


def set_cached_dns(domain: str, record_type: str, data: dict[str, Any]) -> None:
    cache_key = f"dns:{domain.lower()}:{record_type.upper()}"
    set_osint_cached_response(cache_key, "dns_domain", data)


def get_cached_rdap(
    domain: str, ttl_seconds: int = DEFAULT_RDAP_CACHE_TTL
) -> dict[str, Any] | None:
    cache_key = f"rdap:{domain.lower()}"
    return get_osint_cached_response(cache_key, ttl_seconds)


def set_cached_rdap(domain: str, data: dict[str, Any]) -> None:
    cache_key = f"rdap:{domain.lower()}"
    set_osint_cached_response(cache_key, "rdap", data)


def get_cached_rdap_bootstrap(
    ttl_seconds: int = DEFAULT_BOOTSTRAP_CACHE_TTL,
) -> dict[str, Any] | None:
    cache_key = "rdap_bootstrap:dns"
    return get_osint_cached_response(cache_key, ttl_seconds)


def set_cached_rdap_bootstrap(data: dict[str, Any]) -> None:
    cache_key = "rdap_bootstrap:dns"
    set_osint_cached_response(cache_key, "rdap_bootstrap", data)

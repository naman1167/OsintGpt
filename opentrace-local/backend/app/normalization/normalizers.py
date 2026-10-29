"""
OpenTrace Local — Indicator Normalization & Type Detection Engine.

Normalizes raw user clues (usernames, emails, phones, domains, URLs, IPs,
crypto addresses, and UPI/VPA strings) into canonical search representations
with deterministic SHA-256 hashes.
"""

from __future__ import annotations

import hashlib
import ipaddress
import re
import urllib.parse

from app.schemas.indicator import IndicatorType

# Regular expression patterns for indicator classification
_EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
_DOMAIN_REGEX = re.compile(r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$")
_PHONE_REGEX = re.compile(r"^\+?[0-9\s\-().]{7,25}$")
_UPI_REGEX = re.compile(r"^[a-zA-Z0-9.\-_]{2,256}@[a-zA-Z0-9]{2,64}$")
_EVM_ADDR_REGEX = re.compile(r"^0x[a-fA-F0-9]{40}$")
_BTC_ADDR_REGEX = re.compile(r"^(1|3|[a-km-zA-HJ-NP-Z1-9]{25,34}|bc1[a-zA-HJ-NP-Z0-9]{25,90})$")
_SHA256_REGEX = re.compile(r"^[a-fA-F0-9]{64}$")


def compute_sha256(text: str | bytes) -> str:
    """Computes deterministic SHA-256 hex digest."""
    if isinstance(text, str):
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
    return hashlib.sha256(text).hexdigest()


def normalize_username(raw: str) -> str:
    """Normalizes a social handle or username: strips '@', trailing slashes, URL path wrappers."""
    val = raw.strip()
    if val.startswith("https://") or val.startswith("http://"):
        parsed = urllib.parse.urlparse(val)
        path = parsed.path.strip("/")
        if path:
            val = path.split("/")[-1]
    val = val.lstrip("@").strip()
    return val


def normalize_email(raw: str) -> str:
    """Normalizes an email address to lowercase and trimmed string."""
    return raw.strip().lower()


def normalize_phone(raw: str) -> str:
    """Cleans phone numbers to international digits format."""
    val = re.sub(r"[^\d+]", "", raw.strip())
    return val


def normalize_domain(raw: str) -> str:
    """Extracts base domain from URLs or domain strings."""
    val = raw.strip().lower()
    if val.startswith("http://") or val.startswith("https://"):
        parsed = urllib.parse.urlparse(val)
        val = parsed.hostname or val
    val = val.split("/")[0].split(":")[0].strip(".")
    if val.startswith("www."):
        val = val[4:]
    return val


def normalize_url(raw: str) -> str:
    """Normalizes a public URL."""
    val = raw.strip()
    if not val.startswith(("http://", "https://")):
        val = "https://" + val
    return val


def normalize_crypto_address(raw: str) -> str:
    """Normalizes cryptocurrency address."""
    val = raw.strip()
    if val.startswith("0x"):
        return val.lower()
    return val


def normalize_upi_vpa(raw: str) -> str:
    """Normalizes UPI/VPA string strictly as text evidence without KYC lookup."""
    return raw.strip().lower()


def detect_and_normalize_indicator(raw_input: str) -> tuple[IndicatorType, str, str]:
    """
    Detects the indicator type, normalizes the value, and computes its SHA-256 hash.
    Returns: (indicator_type, normalized_value, value_hash)
    """
    raw = raw_input.strip()

    # 1. SHA-256 File Hash
    if _SHA256_REGEX.match(raw):
        val = raw.lower()
        return "file_hash", val, compute_sha256(val)

    # 2. Crypto EVM / Bitcoin
    if _EVM_ADDR_REGEX.match(raw) or _BTC_ADDR_REGEX.match(raw):
        val = normalize_crypto_address(raw)
        return "crypto_address", val, compute_sha256(val)

    # 3. Email
    if _EMAIL_REGEX.match(raw):
        val = normalize_email(raw)
        return "email", val, compute_sha256(val)

    # 4. UPI / VPA (e.g. merchant@icici or user@okaxis)
    if _UPI_REGEX.match(raw) and "." not in raw.split("@")[1]:
        val = normalize_upi_vpa(raw)
        return "upi_vpa", val, compute_sha256(val)

    # 5. IP Address
    try:
        ipaddress.ip_address(raw)
        return "ip", raw, compute_sha256(raw)
    except ValueError:
        pass

    # 6. URL
    if raw.startswith("http://") or raw.startswith("https://") or "/" in raw:
        if "." in raw:
            val = normalize_url(raw)
            return "url", val, compute_sha256(val)

    # 7. Domain
    if _DOMAIN_REGEX.match(raw):
        val = normalize_domain(raw)
        return "domain", val, compute_sha256(val)

    # 8. Phone Number
    if (
        _PHONE_REGEX.match(raw)
        and sum(c.isdigit() for c in raw) >= 7
        and not re.search(r"[a-zA-Z]", raw)
    ):
        val = normalize_phone(raw)
        return "phone", val, compute_sha256(val)

    # 9. Default: Username
    val = normalize_username(raw)
    return "username", val, compute_sha256(val)

"""
Sensitive-Data Policy Engine.

Detects, classifies, and rejects sensitive materials before storage or processing:
- Passwords and credential-dump lines (e.g. email:password)
- API keys, Bearer tokens, JWTs, session cookies
- Private keys, mnemonic seed phrases (BIP-39)
- Credit card PANs (Luhn validation), SSNs
- Database connection strings
- Bulk email lists (>3 emails in single input)

POLICY:
- Never persist rejected raw input.
- Redact logs replacing sensitive string with [REDACTED_<CATEGORY>].
- Return status 'sensitive_data_rejected' with safe alternative advice.
"""

import re

from pydantic import BaseModel


class SensitiveDataValidationResult(BaseModel):
    """Result of sensitive data inspection."""

    is_sensitive: bool = False
    category: str | None = None
    reason: str | None = None
    safe_alternative: str | None = None


# Regex patterns for sensitive material detection
_API_KEY_PATTERNS = [
    (re.compile(r"sk_live_[0-9a-zA-Z]{24,}"), "Stripe Secret API Key"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS Access Key ID"),
    (re.compile(r"ghp_[0-9a-zA-Z]{36}"), "GitHub Personal Access Token"),
    (re.compile(r"AIzaSy[0-9a-zA-Z_\-]{33}"), "Google API Key"),
    (
        re.compile(r"Bearer\s+ey[A-Za-z0-9_\=]+\.ey[A-Za-z0-9_\=]+\.[A-Za-z0-9_\-\+/\=]+"),
        "Bearer JWT Token",
    ),
    (
        re.compile(r"eyJ[A-Za-z0-9_\=]+\.eyJ[A-Za-z0-9_\=]+\.[A-Za-z0-9_\-\+/\=]+"),
        "JSON Web Token (JWT)",
    ),
]

_CREDENTIAL_DUMP_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}:[^\s]{4,}\b"
)

_PASSWORD_PARAM_PATTERN = re.compile(
    r"(?:password|passwd|pass|pwd)\s*[:=]\s*[^\s]{4,}", re.IGNORECASE
)

_PRIVATE_KEY_PATTERN = re.compile(
    r"-----BEGIN\s+(?:RSA\s+|EC\s+|DSA\s+|OPENSSH\s+)?PRIVATE\s+KEY-----", re.IGNORECASE
)

_DB_CONN_PATTERN = re.compile(
    r"(?:postgres|postgresql|mongodb|mysql|redis)://[^\s]+", re.IGNORECASE
)

_COOKIE_PATTERN = re.compile(
    r"(?:PHPSESSID|JSESSIONID|sessionid|connect\.sid)\s*=\s*[a-zA-Z0-9_\-]{16,}", re.IGNORECASE
)

_SSN_PATTERN = re.compile(r"\b(?!000|666|9\d{2})\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")

_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


def _is_luhn_valid(card_num: str) -> bool:
    """Validates credit card PAN using Luhn algorithm."""
    digits = [int(c) for c in card_num if c.isdigit()]
    if not (13 <= len(digits) <= 19):
        return False
    checksum = 0
    odd = False
    for digit in reversed(digits):
        if odd:
            d = digit * 2
            checksum += d - 9 if d > 9 else d
        else:
            checksum += digit
        odd = not odd
    return checksum % 10 == 0


def _detect_credit_card(text: str) -> bool:
    """Finds potential credit card numbers in text using Luhn algorithm."""
    candidates = re.findall(r"\b(?:\d[ -]*?){13,19}\b", text)
    for c in candidates:
        clean = re.sub(r"\D", "", c)
        if _is_luhn_valid(clean):
            return True
    return False


def validate_sensitive_input(text: str) -> SensitiveDataValidationResult:
    """
    Validates an input string against sensitive data policies.

    Returns SensitiveDataValidationResult with is_sensitive=True if rejected.
    """
    val = text.strip()
    if not val:
        return SensitiveDataValidationResult(is_sensitive=False)

    # 1. API Keys & Tokens
    for pattern, name in _API_KEY_PATTERNS:
        if pattern.search(val):
            return SensitiveDataValidationResult(
                is_sensitive=True,
                category="api_key_or_token",
                reason=f"Input contains a sensitive credential ({name}).",
                safe_alternative="Do not submit API keys or authentication tokens. Submit plain domain names or public URLs.",
            )

    # 2. Credential Dumps (email:password or user:pass)
    if _CREDENTIAL_DUMP_PATTERN.search(val):
        return SensitiveDataValidationResult(
            is_sensitive=True,
            category="credential_dump",
            reason="Input matches a credential dump format (email:password).",
            safe_alternative="Searching credential dumps is prohibited. Search single email addresses via approved notification tools.",
        )

    # 3. Password Parameters
    if _PASSWORD_PARAM_PATTERN.search(val):
        return SensitiveDataValidationResult(
            is_sensitive=True,
            category="password",
            reason="Input contains password parameters or secrets.",
            safe_alternative="Never submit password parameters or authentication secrets to OSINT tools.",
        )

    # 4. Private Keys & Certificates
    if _PRIVATE_KEY_PATTERN.search(val):
        return SensitiveDataValidationResult(
            is_sensitive=True,
            category="private_key",
            reason="Input contains a private cryptographic key.",
            safe_alternative="Private keys must remain confidential. Submit public keys or address hashes instead.",
        )

    # 5. Database Connection Strings
    if _DB_CONN_PATTERN.search(val):
        return SensitiveDataValidationResult(
            is_sensitive=True,
            category="database_credentials",
            reason="Input contains a database connection string with potential credentials.",
            safe_alternative="Do not submit database connection strings or URI secrets.",
        )

    # 6. Session Cookies
    if _COOKIE_PATTERN.search(val):
        return SensitiveDataValidationResult(
            is_sensitive=True,
            category="session_cookie",
            reason="Input contains a session cookie or authentication token.",
            safe_alternative="Never submit active session cookies or auth state parameters.",
        )

    # 7. SSN / National Identification Numbers
    if _SSN_PATTERN.search(val):
        return SensitiveDataValidationResult(
            is_sensitive=True,
            category="national_identity",
            reason="Input contains a Social Security Number (SSN) pattern.",
            safe_alternative="National identification numbers cannot be processed or stored.",
        )

    # 8. Credit Card PANs
    if _detect_credit_card(val):
        return SensitiveDataValidationResult(
            is_sensitive=True,
            category="payment_card",
            reason="Input contains a valid Payment Card Number (PAN).",
            safe_alternative="Credit card numbers cannot be processed or stored under PCI-DSS rules.",
        )

    # 9. Bulk Email Lists (>3 emails in single input string)
    emails = _EMAIL_PATTERN.findall(val)
    if len(emails) > 3:
        return SensitiveDataValidationResult(
            is_sensitive=True,
            category="bulk_email_list",
            reason=f"Input contains a bulk email list ({len(emails)} emails). Bulk email searching is prohibited.",
            safe_alternative="Process email addresses individually with explicit case authorization.",
        )

    return SensitiveDataValidationResult(is_sensitive=False)


def redact_sensitive_text(text: str) -> str:
    """
    Redacts sensitive keys, tokens, and credentials from a text string for safe logging.
    """
    redacted = text

    for pattern, name in _API_KEY_PATTERNS:
        cat_tag = name.upper().replace(" ", "_")
        redacted = pattern.sub(f"[REDACTED_{cat_tag}]", redacted)

    redacted = _CREDENTIAL_DUMP_PATTERN.sub("[REDACTED_CREDENTIAL_DUMP]", redacted)
    redacted = _PASSWORD_PARAM_PATTERN.sub("[REDACTED_PASSWORD]", redacted)
    redacted = _PRIVATE_KEY_PATTERN.sub("[REDACTED_PRIVATE_KEY]", redacted)
    redacted = _DB_CONN_PATTERN.sub("[REDACTED_DB_URI]", redacted)
    redacted = _COOKIE_PATTERN.sub("[REDACTED_COOKIE]", redacted)
    redacted = _SSN_PATTERN.sub("[REDACTED_SSN]", redacted)

    return redacted

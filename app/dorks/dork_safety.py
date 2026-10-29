"""
Dork safety policies, placeholder validation, and security sanitization.
"""

from __future__ import annotations

import re
from typing import Any

# Allowed placeholders representing safe, public-facing pivot entities
ALLOWED_PLACEHOLDERS: set[str] = {
    "{username}",
    "{display_name}",
    "{public_profile_url}",
    "{domain}",
    "{public_url}",
    "{organization}",
    "{public_email_domain}",
    "{hashtag}",
}

# Explicitly rejected placeholders that attempt to query or guess sensitive credentials/personal data
REJECTED_PLACEHOLDERS: set[str] = {
    "{password}",
    "{passwd}",
    "{api_key}",
    "{apikey}",
    "{token}",
    "{secret}",
    "{private_key}",
    "{seed_phrase}",
    "{home_address}",
    "{phone_subscriber}",
    "{national_id}",
    "{ssn}",
    "{private_account}",
    "{session_id}",
    "{cookie}",
}

# Blocked keyword tokens — regex patterns with word boundaries or substring detection
BLOCKED_SENSITIVE_KEYWORDS: list[str] = [
    r"\bpassword\b",
    r"\bpasswd\b",
    r"\bsecret\b",
    r"\bapi_key\b",
    r"\bapikey\b",
    r"\btoken\b",
    r"\bcookie\b",
    r"\bprivate_key\b",
    r"\bseed_phrase\b",
    r"\bcredential\b",
    r"\bdump\b",
    r"\bdatabase\b",
    r"\bbackup\b",
    r"\.env\b",
    r"\.sql\b",
    r"\bid_rsa\b",
]

BLOCKED_EXPLOIT_KEYWORDS: list[str] = [
    r"\bsqli\b",
    r"\bunion\s+select\b",
    r"\bxss\b",
    r"\brce\b",
    r"\bssrf\b",
    r"\bshell\b",
    r"\bcommand\s+injection\b",
    r"\bexploit\b",
    r"\binurl:admin\b",
    r"\binurl:login\b",
    r"\binurl:wp-admin\b",
    r"\binurl:phpmyadmin\b",
    r"\bwebcamXP\b",
    r"\bliveview\.shtml\b",
    r"\baxis-cgi\b",
]

BLOCKED_PRIVATE_PERSON_KEYWORDS: list[str] = [
    r"\bdox\b",
    r"\bdoxbin\b",
    r"\bnational_id\b",
    r"\baadhaar\b",
    r"\bssn\b",
    r"\bsin\b",
    r"\bcredit_card\b",
    r"\bcvv\b",
]


def extract_placeholders(template_text: str) -> list[str]:
    """Finds all {placeholder} tags in the template."""
    return re.findall(r"\{[a-zA-Z0-9_]+\}", template_text)


def validate_placeholders(placeholders: list[str]) -> tuple[bool, str | None]:
    """
    Validates that all placeholders belong to the safe whitelist and none to the rejected list.
    """
    for ph in placeholders:
        if ph in REJECTED_PLACEHOLDERS:
            return False, f"Rejected placeholder detected: '{ph}' targeting sensitive information."
        if ph not in ALLOWED_PLACEHOLDERS:
            return False, f"Unknown or unapproved placeholder: '{ph}'."
    return True, None


def check_sensitive_keywords(text: str) -> list[str]:
    """Checks if any sensitive keyword regex patterns match in the given text."""
    matches: list[str] = []
    text_lower = text.lower()

    for pattern in BLOCKED_SENSITIVE_KEYWORDS:
        if re.search(pattern, text_lower):
            matches.append(pattern.replace(r"\b", "").replace(r"\s+", " "))

    for pattern in BLOCKED_EXPLOIT_KEYWORDS:
        if re.search(pattern, text_lower):
            matches.append(pattern.replace(r"\b", "").replace(r"\s+", " "))

    for pattern in BLOCKED_PRIVATE_PERSON_KEYWORDS:
        if re.search(pattern, text_lower):
            matches.append(pattern.replace(r"\b", "").replace(r"\s+", " "))

    return matches


def sanitize_placeholder_value(value: str) -> str:
    """
    Sanitizes user input before placing it into a dork template:
    - Strips dangerous control chars and quotes that could escape template structure.
    - Limits token length to 100 chars to avoid buffer/query abuse.
    - Prevents prompt injection payloads from altering search logic.
    """
    # Remove quotes, newlines, control characters
    clean = re.sub(r'[\r\n\t"\']+', " ", value).strip()
    return clean[:100]


def render_dork_template(
    template: str,
    substitutions: dict[str, Any],
) -> tuple[str, bool, str | None]:
    """
    Renders a dork template with validated, sanitized placeholder values.
    Returns (rendered_query, is_safe, error_message).
    """
    # 1. Check placeholders in template
    phs = extract_placeholders(template)
    valid_phs, ph_err = validate_placeholders(phs)
    if not valid_phs:
        return "", False, ph_err

    # 2. Check for missing required values
    for ph in phs:
        key = ph.strip("{}")
        if key not in substitutions or not str(substitutions[key]).strip():
            return "", False, f"Missing required substitution value for placeholder '{ph}'."

    # 3. Perform sanitized substitutions
    rendered = template
    for ph in phs:
        key = ph.strip("{}")
        raw_val = str(substitutions[key])
        clean_val = sanitize_placeholder_value(raw_val)
        rendered = rendered.replace(ph, clean_val)

    # 4. Final safety check on rendered query
    keyword_violations = check_sensitive_keywords(rendered)
    if keyword_violations:
        return (
            "",
            False,
            f"Rendered query contains blocked security keywords: {', '.join(keyword_violations)}",
        )

    return rendered, True, None

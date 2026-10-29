"""
Unit tests for Dork Safety, placeholder validation, and security sanitization.
"""

from app.dorks.dork_safety import (
    check_sensitive_keywords,
    render_dork_template,
    sanitize_placeholder_value,
    validate_placeholders,
)


def test_allowed_vs_rejected_placeholders() -> None:
    # Safe placeholders
    is_valid, err = validate_placeholders(["{username}", "{domain}"])
    assert is_valid is True
    assert err is None

    # Rejected placeholders
    for bad_ph in ["{password}", "{api_key}", "{token}", "{seed_phrase}", "{private_key}"]:
        is_valid, err = validate_placeholders([bad_ph])
        assert is_valid is False
        assert "Rejected placeholder" in str(err)

    # Unknown placeholder
    is_valid, err = validate_placeholders(["{arbitrary_unknown}"])
    assert is_valid is False
    assert "Unknown or unapproved placeholder" in str(err)


def test_sensitive_keyword_detection() -> None:
    # Blocked sensitive credential keywords
    assert len(check_sensitive_keywords("site:example.com inurl:password")) >= 1
    assert len(check_sensitive_keywords("site:example.com filetype:sql dump")) >= 1
    assert len(check_sensitive_keywords("site:example.com token=")) >= 1

    # Blocked exploit keywords
    assert len(check_sensitive_keywords("site:example.com id=1 union select")) >= 1
    assert len(check_sensitive_keywords("site:example.com inurl:admin")) >= 1
    assert len(check_sensitive_keywords("site:example.com inurl:wp-admin")) >= 1

    # Safe text has no violations
    assert len(check_sensitive_keywords('site:instagram.com "johndoe"')) == 0
    assert len(check_sensitive_keywords("site:example.com filetype:pdf")) == 0


def test_safe_placeholder_rendering() -> None:
    template = 'site:instagram.com "{username}"'
    rendered, is_safe, err = render_dork_template(template, {"username": "alice_sec"})
    assert is_safe is True
    assert err is None
    assert rendered == 'site:instagram.com "alice_sec"'


def test_placeholder_rendering_rejects_missing_values() -> None:
    template = 'site:instagram.com "{username}" "{display_name}"'
    _rendered, is_safe, err = render_dork_template(template, {"username": "alice_sec"})
    assert is_safe is False
    assert "Missing required substitution value" in str(err)


def test_placeholder_rendering_rejects_injected_sensitive_payloads() -> None:
    template = 'site:example.com "{username}"'
    # Attacker tries to inject a sensitive keyword payload into username
    _rendered, is_safe, err = render_dork_template(template, {"username": "admin password token"})
    assert is_safe is False
    assert "contains blocked security keywords" in str(err)


def test_input_sanitization_strips_quotes_and_newlines() -> None:
    raw_input = 'malicious"user\n\rtoken; DROP TABLE'
    sanitized = sanitize_placeholder_value(raw_input)
    assert '"' not in sanitized
    assert "\n" not in sanitized
    assert "\r" not in sanitized

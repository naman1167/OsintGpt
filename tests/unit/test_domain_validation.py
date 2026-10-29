from app.core.domain_validation import extract_and_validate_domain


def test_valid_domain_standard() -> None:
    res = extract_and_validate_domain("example.com")
    assert res.is_valid is True
    assert res.normalized_domain == "example.com"
    assert res.registrable_domain == "example.com"
    assert res.tld == "com"


def test_valid_subdomain_and_two_level_tld() -> None:
    res = extract_and_validate_domain("mail.sub.example.co.uk")
    assert res.is_valid is True
    assert res.normalized_domain == "mail.sub.example.co.uk"
    assert res.registrable_domain == "example.co.uk"
    assert res.tld == "co.uk"


def test_url_extraction_http_and_https() -> None:
    res1 = extract_and_validate_domain("https://secure.bank.com/login?ref=123")
    assert res1.is_valid is True
    assert res1.normalized_domain == "secure.bank.com"
    assert res1.registrable_domain == "bank.com"

    res2 = extract_and_validate_domain("http://target-site.org:8080/path")
    assert res2.is_valid is True
    assert res2.normalized_domain == "target-site.org"
    assert res2.registrable_domain == "target-site.org"


def test_email_domain_extraction() -> None:
    res = extract_and_validate_domain("phisher@malicious-lure.net")
    assert res.is_valid is True
    assert res.normalized_domain == "malicious-lure.net"
    assert res.registrable_domain == "malicious-lure.net"


def test_trailing_dot_and_case_normalization() -> None:
    res = extract_and_validate_domain("  ExAmPlE.Co.In.  ")
    assert res.is_valid is True
    assert res.normalized_domain == "example.co.in"
    assert res.registrable_domain == "example.co.in"
    assert res.tld == "co.in"


def test_internationalized_domain_name_idn() -> None:
    # German IDN: münchen.de
    res = extract_and_validate_domain("münchen.de")
    assert res.is_valid is True
    assert res.normalized_domain == "münchen.de"
    assert res.registrable_domain == "münchen.de"
    assert res.tld == "de"


def test_reject_embedded_credentials_in_url() -> None:
    res = extract_and_validate_domain("http://admin:secretpassword@malicious.com")
    assert res.is_valid is False
    assert "credentials" in (res.error_reason or "").lower()


def test_reject_localhost_and_internal_domains() -> None:
    assert extract_and_validate_domain("localhost").is_valid is False
    assert extract_and_validate_domain("http://localhost:3000").is_valid is False
    assert extract_and_validate_domain("server.local").is_valid is False
    assert extract_and_validate_domain("corp.internal").is_valid is False
    assert extract_and_validate_domain("device.lan").is_valid is False


def test_reject_ip_literals() -> None:
    assert extract_and_validate_domain("192.168.1.1").is_valid is False
    assert extract_and_validate_domain("8.8.8.8").is_valid is False
    assert extract_and_validate_domain("::1").is_valid is False


def test_reject_unsupported_schemes_and_malformed() -> None:
    assert extract_and_validate_domain("file:///etc/passwd").is_valid is False
    assert extract_and_validate_domain("javascript:alert(1)").is_valid is False
    assert extract_and_validate_domain("").is_valid is False
    assert extract_and_validate_domain("invalid..domain").is_valid is False

from unittest.mock import patch

from app.core.url_validation import is_ip_blocked, validate_and_normalize_url


def test_valid_standard_urls() -> None:
    val1 = validate_and_normalize_url("https://example.com/login?param=1")
    assert val1.is_valid is True
    assert val1.normalized_url == "https://example.com/login?param=1"
    assert val1.host == "example.com"
    assert val1.port == 443

    val2 = validate_and_normalize_url("http://target.org:8080/path")
    assert val2.is_valid is True
    assert val2.normalized_url == "http://target.org:8080/path"
    assert val2.port == 8080


def test_reject_dangerous_schemes() -> None:
    for bad_url in [
        "file:///etc/passwd",
        "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
        "javascript:alert(document.cookie)",
        "ftp://ftp.server.com/file.zip",
        "gopher://127.0.0.1:70",
    ]:
        val = validate_and_normalize_url(bad_url)
        assert val.is_valid is False
        assert "scheme" in (val.error_reason or "").lower()


def test_reject_embedded_credentials() -> None:
    val = validate_and_normalize_url("http://admin:secret123@target.com/admin")
    assert val.is_valid is False
    assert "credentials" in (val.error_reason or "").lower()


def test_reject_private_and_loopback_ips() -> None:
    for bad_ip in [
        "127.0.0.1",
        "10.0.0.1",
        "172.16.5.20",
        "192.168.1.1",
        "169.254.169.254",
        "::1",
    ]:
        val = validate_and_normalize_url(f"http://{bad_ip}/status")
        assert val.is_valid is False
        assert val.is_ip_literal is True


def test_reject_internal_hostnames_and_suffixes() -> None:
    for bad_host in [
        "http://localhost/test",
        "http://metadata.google.internal/computeMetadata/v1",
        "http://instance-data/latest/meta-data",
        "http://dc1.corp/login",
        "http://printer.local/admin",
        "http://router.lan",
    ]:
        val = validate_and_normalize_url(bad_host)
        assert val.is_valid is False
        assert (
            "prohibited" in (val.error_reason or "").lower()
            or "internal" in (val.error_reason or "").lower()
        )


def test_dns_rebinding_protection() -> None:
    # Simulate a domain that resolves to a private IP 127.0.0.1
    mock_addrinfo = [(socket_af, 1, 6, "", ("127.0.0.1", 80)) for socket_af in [2]]

    with patch("socket.getaddrinfo", return_value=mock_addrinfo):
        val = validate_and_normalize_url("http://attacker-rebinding.com", check_dns_rebinding=True)
        assert val.is_valid is False
        assert "dns rebinding" in (val.error_reason or "").lower()


def test_is_ip_blocked_helper() -> None:
    assert is_ip_blocked("127.0.0.1") is True
    assert is_ip_blocked("169.254.169.254") is True
    assert is_ip_blocked("10.10.10.10") is True
    assert is_ip_blocked("8.8.8.8") is False
    assert is_ip_blocked("93.184.216.34") is False

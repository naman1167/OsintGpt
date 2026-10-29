from app.core.ssrf import is_safe_url


def test_ssrf_protection_loopback() -> None:
    assert not is_safe_url("http://127.0.0.1")
    assert not is_safe_url("http://localhost")
    assert not is_safe_url("http://[::1]")


def test_ssrf_protection_private_ip() -> None:
    assert not is_safe_url("http://192.168.1.1")
    assert not is_safe_url("http://10.0.0.1")
    assert not is_safe_url("http://172.16.0.1")


def test_ssrf_protection_link_local() -> None:
    assert not is_safe_url("http://169.254.169.254")


def test_ssrf_protection_internal_domains() -> None:
    assert not is_safe_url("http://mywebsite.local")
    assert not is_safe_url("http://server.lan")
    assert not is_safe_url("http://internal.internal")


def test_ssrf_protection_invalid_scheme() -> None:
    assert not is_safe_url("file:///etc/passwd")
    assert not is_safe_url("ftp://12.34.56.78")


def test_ssrf_protection_safe_url() -> None:
    # google.com is a valid public domain with public IP
    assert is_safe_url("https://www.google.com")

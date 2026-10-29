from app.evidence.deduplicator import calculate_content_hash, canonicalize_url


def test_canonicalize_url_tracking_parameters() -> None:
    url1 = "https://www.instagram.com/scammer_bob/?utm_source=copy&utm_medium=social&igsh=123"
    url2 = "https://instagram.com/scammer_bob"
    assert canonicalize_url(url1) == canonicalize_url(url2)


def test_canonicalize_url_casing_and_slashes() -> None:
    url1 = "HTTP://instagram.com/username/"
    url2 = "https://instagram.com/username"
    assert canonicalize_url(url1) == canonicalize_url(url2)


def test_calculate_content_hash() -> None:
    hash1 = calculate_content_hash(
        "https://instagram.com/scammer_bob/?utm_source=copy", "  Cryptocurrency helper profile. "
    )
    hash2 = calculate_content_hash(
        "https://instagram.com/scammer_bob/", "Cryptocurrency helper profile."
    )
    assert hash1 == hash2

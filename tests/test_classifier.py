from app.classifiers.instagram import classify_instagram_url


def test_classify_instagram_url() -> None:
    # Profile
    assert classify_instagram_url("https://www.instagram.com/example_user/") == "profile"
    assert classify_instagram_url("instagram.com/example_user") == "profile"

    # Post / Reel
    assert classify_instagram_url("instagram.com/p/C_abc_xyz/") == "post"
    assert classify_instagram_url("https://instagram.com/reel/12345/") == "reel"
    assert classify_instagram_url("https://www.instagram.com/reels/12345/") == "reel"

    # Story
    assert classify_instagram_url("https://instagram.com/stories/username/1234/") == "story"
    assert classify_instagram_url("https://instagram.com/stories/highlights/1234/") == "story"

    # Hashtag
    assert classify_instagram_url("https://instagram.com/explore/tags/fraud/") == "hashtag"

    # External / Unknown
    assert classify_instagram_url("https://google.com/") == "external"
    assert classify_instagram_url("https://instagram.com/explore/") == "unknown"
    assert classify_instagram_url("https://instagram.com/") == "unknown"

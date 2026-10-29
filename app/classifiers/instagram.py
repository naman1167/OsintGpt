import re
from urllib.parse import urlparse

# Standard Instagram system paths that are not usernames
INSTAGRAM_SYSTEM_KEYWORDS = {
    "explore",
    "developer",
    "about",
    "blog",
    "press",
    "api",
    "legal",
    "terms",
    "privacy",
    "directory",
    "emails",
    "direct",
    "accounts",
    "oauth",
    "graphql",
    "p",
    "reel",
    "reels",
    "stories",
    "tv",
    "s",
    "h",
}


def classify_instagram_url(url: str) -> str:
    """
    Classifies the shape of a URL as:
    profile, post, reel, story, hashtag, external, or unknown.
    This does not run any requests or scraping.
    """
    if not url:
        return "unknown"

    # Normalize url format
    u = url.strip()
    if not u.startswith(("http://", "https://")):
        u = "https://" + u

    try:
        parsed = urlparse(u)
    except Exception:
        return "unknown"

    domain = parsed.netloc.lower()

    # If it doesn't belong to instagram, it's external
    if not any(sub in domain for sub in ["instagram.com", "instagr.am"]):
        return "external"

    path = parsed.path.strip("/")
    segments = [s for s in path.split("/") if s]

    if not segments:
        return "unknown"

    first_segment = segments[0].lower()

    if first_segment == "p":
        return "post"
    elif first_segment in ("reel", "reels"):
        return "reel"
    elif first_segment in ("stories", "stories"):
        # e.g., instagram.com/stories/username/123
        return "story"
    elif first_segment == "explore" and len(segments) > 1 and segments[1].lower() == "tags":
        return "hashtag"
    elif first_segment == "tv":
        return "reel"  # IGTV is post/reel style

    # Handle highlights
    if "highlight" in path.lower() or "highlights" in path.lower():
        return "story"

    # Profile shape is generally instagram.com/<username> where <username> is not system keyword
    if first_segment not in INSTAGRAM_SYSTEM_KEYWORDS:
        # Check that it fits username format (letters, numbers, underscores, dots)
        if re.match(r"^[a-zA-Z0-9\._]+$", first_segment):
            return "profile"

    return "unknown"

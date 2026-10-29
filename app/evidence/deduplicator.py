import hashlib
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

# Standard query tracking parameters to strip for deduplication
TRACKING_PARAMETERS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "igsh",
    "igshid",
    "ref",
    "s",
    "si",
    "gclid",
    "cid",
    "_hsenc",
    "_hsmi",
    "mc_cid",
    "mc_eid",
}


def canonicalize_url(url: str) -> str:
    """
    Standardizes a URL to prevent duplicate records.
    - Lowers hostname.
    - Strips 'www.' prefix.
    - Strips trailing slash from path.
    - Removes common tracking query parameters.
    - Strips fragment identifiers.
    """
    if not url:
        return ""

    u = url.strip()
    u_lower = u.lower()
    if not (u_lower.startswith("http://") or u_lower.startswith("https://")):
        u = "https://" + u

    try:
        parsed = urlparse(u)
        scheme = parsed.scheme.lower()
        if scheme == "http":
            scheme = "https"

        # Lowercase and clean netloc
        netloc = parsed.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]

        # Standardize path
        path = parsed.path.rstrip("/")
        if not path:
            path = "/"

        # Filter tracking parameters from queries
        q_params = parse_qsl(parsed.query)
        clean_params = [(k, v) for k, v in q_params if k.lower() not in TRACKING_PARAMETERS]

        # Sort queries so that ordering doesn't affect hashing
        clean_params.sort(key=lambda x: x[0])

        query = urlencode(clean_params)

        # Reconstruct URL (drop fragment)
        return urlunparse((scheme, netloc, path, parsed.params, query, ""))
    except Exception:
        return url


def calculate_content_hash(url: str, snippet: str) -> str:
    """
    Generates a unique SHA-256 content hash of the canonical URL and snippet.
    """
    canon_url = canonicalize_url(url)
    clean_snippet = (snippet or "").strip().lower()
    combined = f"{canon_url}|{clean_snippet}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()

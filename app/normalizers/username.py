import re
from typing import Any
from urllib.parse import urlparse


def normalize_general_input(input_type: str, value: str) -> str:
    """
    Safely normalizes input clues based on their type.
    Does not store sensitive tokens/passwords.
    """
    val = value.strip()
    if not val:
        return ""

    if input_type == "email":
        return val.lower()

    elif input_type == "phone":
        # Keep digits and handle national phone prefixes
        prefix = "+" if val.startswith("+") else ""
        digits = "".join(c for c in val if c.isdigit())
        if not prefix:
            if len(digits) == 10 and digits[0] in "6789":
                return f"+91{digits}"
            elif len(digits) == 11 and digits.startswith("0") and digits[1] in "6789":
                return f"+91{digits[1:]}"
            elif len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
                return f"+{digits}"
        return f"{prefix}{digits}"

    elif input_type == "upi":
        # UPI VPA format: username@bank
        return val.lower().replace(" ", "")

    elif input_type == "username":
        return extract_username(val)

    elif input_type == "profile_url":
        return val.strip()

    return val


def extract_username(value: str) -> str:
    """
    Extracts a raw username from a string, handles URL wrapping and leading '@'.
    """
    val = value.strip()
    # Handle protocol-relative or missing protocol URLs
    if not val.startswith(("http://", "https://")) and ("." in val.split("/")[0] and "/" in val):
        val = "https://" + val

    if val.startswith(("http://", "https://")):
        try:
            parsed = urlparse(val)
            path = parsed.path.strip("/")
            # Instagram post/reel urls look like: instagram.com/p/abc or instagram.com/reel/abc
            # In these cases, the username isn't the first path segment. But for profile URLs, it is.
            segments = [s for s in path.split("/") if s]
            if segments:
                # If it's a post/reel/story, the first segment is p/reel/stories, so username is not here
                # But for profile URL: instagram.com/username
                if segments[0] in (
                    "p",
                    "reel",
                    "reels",
                    "stories",
                    "tv",
                    "s",
                    "hashtag",
                    "explore",
                ):
                    if len(segments) > 1 and segments[0] not in ("hashtag", "explore"):
                        # We return the first segment as username if we can find it, but post/reel urls
                        # are handled by Instagram URL Classifier. If a user inputs a post URL,
                        # we can't reliably extract username without scraping (which is out of scope).
                        return segments[1]
                    return ""
                return segments[0]
        except Exception:
            pass

    # Remove leading '@'
    if val.startswith("@"):
        val = val[1:]

    # Remove query parameters or extra slashes if any are left
    val = val.split("?")[0].split("/")[0]

    # Remove leading/trailing/internal whitespace
    val = "".join(val.split())
    return val


def generate_variants(username: str) -> list[str]:
    """
    Generates conservative username variants (max 20).
    Variants: exact, lowercase, dot, hyphen, underscore, and no-separator forms.
    """
    if not username:
        return []

    # Clean the input username first
    clean_username = extract_username(username)
    if not clean_username:
        return []

    variants_set = {clean_username}

    # Add lowercase version
    variants_set.add(clean_username.lower())

    # Split using common separators
    parts = re.split(r"[\._\-]", clean_username)
    parts = [p for p in parts if p]

    if len(parts) > 1 and len(parts) <= 4:
        # Generate separator combinations
        separators = [".", "-", "_", ""]
        for sep in separators:
            # Title/Original case combination
            combined = sep.join(parts)
            variants_set.add(combined)
            variants_set.add(combined.lower())

            # Lowercase all parts combination
            lower_parts = [p.lower() for p in parts]
            combined_lower = sep.join(lower_parts)
            variants_set.add(combined_lower)

    # If the username contains no separator, generate basic variants with common separators
    # but only for simple 2-word split if we can detect case change, e.g. ExampleUser -> Example_User
    elif len(parts) == 1:
        # Detect CamelCase split: e.g. ExampleUser -> ['Example', 'User']
        camel_parts = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\d|\W|$)|\d+", clean_username)
        if len(camel_parts) > 1 and len(camel_parts) <= 4:
            separators = [".", "-", "_", ""]
            for sep in separators:
                combined = sep.join(camel_parts)
                variants_set.add(combined)
                variants_set.add(combined.lower())

    # Filter variants to preserve conservative matching, limit to 20
    # Keep only alphanumeric + separators
    result = []
    for var in sorted(variants_set, key=len):
        if re.match(r"^[a-zA-Z0-9\._\-]+$", var):
            result.append(var)
        if len(result) >= 20:
            break

    return result


def normalize_username_info(original: str) -> dict[str, Any]:
    """
    Returns original value, canonical username, variants, and any warnings.
    """
    canonical = extract_username(original)
    variants = generate_variants(canonical)
    warnings = []

    if not canonical:
        warnings.append("Could not extract a valid username from input")

    return {
        "original": original,
        "canonical": canonical,
        "variants": variants,
        "warnings": warnings,
    }

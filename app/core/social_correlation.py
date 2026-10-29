"""
Username normalization, variant generation, and social profile correlation engine.

POLICY:
- Username matches are investigative leads, NOT proof of identity.
- Never merges profiles into one person without independent evidence.
- Contradictory evidence lowers confidence and is explicitly recorded.
- Human analyst review is required to elevate confidence to high.
"""

import re

from app.tools.adapters.social_base import (
    ConfidenceLevel,
    RelationshipType,
    SocialCorrelationResult,
    SocialProfileMatch,
    VerificationStatus,
)

_COMMON_DISCLAIMER = (
    "A public username or profile match is an investigative lead, NOT proof of identity. "
    "Usernames on public platforms can be registered by independent individuals."
)


def normalize_username(raw: str) -> str:
    """
    Normalizes a username string:
    - Strips whitespace
    - Converts to lowercase
    - Strips leading '@' symbol
    - Removes trailing slashes
    """
    val = raw.strip()
    if val.startswith("@"):
        val = val[1:]
    val = val.rstrip("/").strip().lower()
    return val


def generate_username_variants(username: str, budget: int = 5) -> list[str]:
    """
    Generates conservative username variants within a strict budget.

    Examples for 'john.doe':
    - 'john.doe' (canonical)
    - 'johndoe' (no punctuation)
    - 'john_doe' (underscore variant)
    - 'johndoe1' (numeric suffix)
    """
    norm = normalize_username(username)
    if not norm:
        return []

    variants: list[str] = [norm]

    # Variant 1: Remove dots/underscores/hyphens
    no_punct = re.sub(r"[._\-]", "", norm)
    if no_punct and no_punct not in variants:
        variants.append(no_punct)

    # Variant 2: Replace dots with underscores or vice versa
    if "." in norm:
        underscore_ver = norm.replace(".", "_")
        if underscore_ver not in variants:
            variants.append(underscore_ver)

    if "_" in norm:
        dot_ver = norm.replace("_", ".")
        if dot_ver not in variants:
            variants.append(dot_ver)

    # Variant 3: Strip trailing numbers if present (e.g. 'johndoe123' -> 'johndoe')
    stripped_num = re.sub(r"\d+$", "", norm)
    if stripped_num and len(stripped_num) >= 3 and stripped_num not in variants:
        variants.append(stripped_num)

    # Variant 4: Add '1' suffix if clean
    if not norm[-1].isdigit():
        suffixed = f"{norm}1"
        if suffixed not in variants:
            variants.append(suffixed)

    return variants[:budget]


def evaluate_relationship(
    canonical_username: str,
    target_username: str,
    platform_count: int = 1,
    is_user_supplied_link: bool = False,
    is_contradictory: bool = False,
) -> tuple[RelationshipType, ConfidenceLevel, str]:
    """
    Evaluates the relationship type, confidence level, and rationale for a profile match.

    Rules:
    - Exact match on 1 platform -> exact_username_match, low
    - Exact match on 2+ platforms -> exact_username_match, low or medium
    - Variant match -> variant_username_match, low
    - Subject-supplied public link -> public_url_reference, medium
    - Contradictory signal -> contradiction, low
    """
    c_norm = normalize_username(canonical_username)
    t_norm = normalize_username(target_username)

    if is_contradictory:
        return (
            "contradiction",
            "low",
            f"Profile username '{t_norm}' contradicts target username '{c_norm}'. Confidence downgraded.",
        )

    if is_user_supplied_link:
        return (
            "public_url_reference",
            "medium",
            "Profile URL was explicitly supplied in target clues or subject reference.",
        )

    if c_norm == t_norm:
        if platform_count >= 2:
            return (
                "exact_username_match",
                "medium",
                f"Exact username '{c_norm}' found across {platform_count} independent public platforms.",
            )
        else:
            return (
                "exact_username_match",
                "low",
                f"Exact username '{c_norm}' found on single public platform. Lead only.",
            )
    else:
        return (
            "variant_username_match",
            "low",
            f"Target username '{t_norm}' is a variant of canonical username '{c_norm}'. Conservative lead.",
        )


def correlate_profiles(
    matches: list[SocialProfileMatch],
    canonical_username: str,
    user_supplied_urls: list[str] | None = None,
) -> list[SocialCorrelationResult]:
    """
    Aggregates profile matches into structured SocialCorrelationResult items.
    Deduplicates findings, calculates confidence, and checks for contradictions.
    """
    c_norm = normalize_username(canonical_username)
    supplied_urls_set = {u.strip().lower() for u in (user_supplied_urls or [])}

    # Filter to 'found' matches only
    found_matches = [m for m in matches if m.status == "found"]

    # Count platforms with exact match
    exact_matches_count = len(
        {
            m.platform.lower()
            for m in found_matches
            if normalize_username(m.canonical_username) == c_norm
        }
    )

    seen_urls: set[str] = set()
    results: list[SocialCorrelationResult] = []

    for match in found_matches:
        url_lower = match.profile_url.strip().lower()
        if url_lower in seen_urls:
            continue
        seen_urls.add(url_lower)

        m_username = normalize_username(match.canonical_username)
        is_user_supplied = url_lower in supplied_urls_set

        # Check for contradiction (e.g. profile is for a completely different name/topic)
        is_contradiction = False
        if match.title:
            title_lower = match.title.lower()
            if "suspended" in title_lower or "404" in title_lower or "not found" in title_lower:
                is_contradiction = True

        rel_type, confidence, reason = evaluate_relationship(
            canonical_username=c_norm,
            target_username=m_username,
            platform_count=exact_matches_count,
            is_user_supplied_link=is_user_supplied,
            is_contradictory=is_contradiction,
        )

        res = SocialCorrelationResult(
            canonical_username=c_norm,
            variant=m_username,
            platform=match.platform,
            profile_url=match.profile_url,
            source_url=match.profile_url,
            source_type="social_profile_correlation",
            title=match.title or f"{match.platform} Profile: @{m_username}",
            snippet=match.snippet or f"Public profile found for @{m_username} on {match.platform}.",
            relationship_type=rel_type,
            reason=reason,
            confidence=confidence,
            verification_status="unverified",
            limitations=[_COMMON_DISCLAIMER],
            status="success",
            raw_data=match.model_dump(),
        )
        results.append(res)

    return results


def update_verification_status(
    correlation: SocialCorrelationResult,
    new_status: VerificationStatus,
    analyst_notes: str | None = None,
) -> SocialCorrelationResult:
    """
    Applies human verification status transition (unverified -> reviewed/approved/rejected).
    Updates confidence if approved after analyst review.
    """
    updated = correlation.model_copy()
    updated.verification_status = new_status
    if analyst_notes:
        updated.analyst_notes = analyst_notes

    # Human review approval elevates lead confidence
    if new_status == "approved" and updated.confidence in ("low", "medium"):
        updated.confidence = "medium" if updated.confidence == "low" else "high"
        updated.reason += " (Elevated via human analyst review)."
    elif new_status == "rejected":
        updated.confidence = "low"
        updated.relationship_type = "contradiction"
        updated.reason = "Rejected by human analyst review."

    return updated

"""Unit tests for social_correlation.py — username normalization, variants, relationship evaluation, and human review."""

from app.core.social_correlation import (
    correlate_profiles,
    evaluate_relationship,
    generate_username_variants,
    normalize_username,
    update_verification_status,
)
from app.tools.adapters.social_base import SocialCorrelationResult, SocialProfileMatch


class TestNormalizeUsername:
    def test_basic_normalization(self) -> None:
        assert normalize_username("  JohnDoe  ") == "johndoe"

    def test_strip_leading_at(self) -> None:
        assert normalize_username("@johndoe") == "johndoe"
        assert normalize_username("  @johndoe  ") == "johndoe"

    def test_strip_trailing_slash(self) -> None:
        assert normalize_username("johndoe/") == "johndoe"
        assert normalize_username("@johndoe///") == "johndoe"

    def test_empty_string(self) -> None:
        assert normalize_username("") == ""
        assert normalize_username("   ") == ""


class TestGenerateUsernameVariants:
    def test_canonical_is_first(self) -> None:
        vars_list = generate_username_variants("John.Doe")
        assert vars_list[0] == "john.doe"

    def test_budget_cap_respected(self) -> None:
        vars_list = generate_username_variants("john.doe", budget=2)
        assert len(vars_list) <= 2

    def test_punct_stripping_variant(self) -> None:
        vars_list = generate_username_variants("john.doe")
        assert "johndoe" in vars_list

    def test_underscore_variant(self) -> None:
        vars_list = generate_username_variants("john.doe")
        assert "john_doe" in vars_list

    def test_empty_username(self) -> None:
        assert generate_username_variants("") == []


class TestEvaluateRelationship:
    def test_single_platform_exact_match(self) -> None:
        rel_type, confidence, _ = evaluate_relationship(
            canonical_username="johndoe",
            target_username="johndoe",
            platform_count=1,
        )
        assert rel_type == "exact_username_match"
        assert confidence == "low"

    def test_multi_platform_exact_match(self) -> None:
        rel_type, confidence, _ = evaluate_relationship(
            canonical_username="johndoe",
            target_username="johndoe",
            platform_count=3,
        )
        assert rel_type == "exact_username_match"
        assert confidence == "medium"

    def test_variant_username_match(self) -> None:
        rel_type, confidence, _ = evaluate_relationship(
            canonical_username="johndoe",
            target_username="john_doe",
            platform_count=1,
        )
        assert rel_type == "variant_username_match"
        assert confidence == "low"

    def test_user_supplied_link(self) -> None:
        rel_type, confidence, _ = evaluate_relationship(
            canonical_username="johndoe",
            target_username="johndoe",
            is_user_supplied_link=True,
        )
        assert rel_type == "public_url_reference"
        assert confidence == "medium"

    def test_contradiction(self) -> None:
        rel_type, confidence, _ = evaluate_relationship(
            canonical_username="johndoe",
            target_username="johndoe",
            is_contradictory=True,
        )
        assert rel_type == "contradiction"
        assert confidence == "low"


class TestCorrelateProfiles:
    def test_deduplication_and_filtering(self) -> None:
        matches = [
            SocialProfileMatch(
                platform="GitHub",
                canonical_username="johndoe",
                profile_url="https://github.com/johndoe",
                status="found",
            ),
            # Duplicate URL
            SocialProfileMatch(
                platform="GitHub",
                canonical_username="johndoe",
                profile_url="https://github.com/johndoe",
                status="found",
            ),
            # Not found profile should be ignored in correlation results
            SocialProfileMatch(
                platform="Reddit",
                canonical_username="johndoe",
                profile_url="https://reddit.com/user/johndoe",
                status="not_found",
            ),
        ]

        results = correlate_profiles(matches, "johndoe")
        assert len(results) == 1
        assert results[0].platform == "GitHub"
        assert results[0].relationship_type == "exact_username_match"


class TestHumanVerificationStatusTransitions:
    def test_approve_elevates_confidence(self) -> None:
        res = SocialCorrelationResult(
            canonical_username="johndoe",
            variant="johndoe",
            platform="GitHub",
            profile_url="https://github.com/johndoe",
            source_url="https://github.com/johndoe",
            relationship_type="exact_username_match",
            reason="Exact username match",
            confidence="low",
            verification_status="unverified",
        )

        updated = update_verification_status(
            res, "approved", "Verified by analyst via avatar match"
        )
        assert updated.verification_status == "approved"
        assert updated.confidence == "medium"
        assert updated.analyst_notes == "Verified by analyst via avatar match"

    def test_reject_downgrades_to_contradiction(self) -> None:
        res = SocialCorrelationResult(
            canonical_username="johndoe",
            variant="johndoe",
            platform="GitHub",
            profile_url="https://github.com/johndoe",
            source_url="https://github.com/johndoe",
            relationship_type="exact_username_match",
            reason="Exact username match",
            confidence="medium",
            verification_status="unverified",
        )

        updated = update_verification_status(
            res, "rejected", "Profile belongs to different individual"
        )
        assert updated.verification_status == "rejected"
        assert updated.relationship_type == "contradiction"
        assert updated.confidence == "low"

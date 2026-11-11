import pytest
from app.core.instagram_recovery_hunter import (
    probe_instagram_recovery,
    _generate_email_permutations,
    _calculate_mask_match_score,
    _extract_profile_data,
)


def test_email_permutations_generation():
    perms = _generate_email_permutations("Naman", "Sethi", "namansethiiii", ["namansethi1167@gmail.com"])
    assert len(perms) > 0
    assert any("namansethi" in p for p in perms)
    assert "namansethi1167" in perms


def test_calculate_mask_match_score():
    # Exact match: starts with 'n', ends with '7', length 14
    score1 = _calculate_mask_match_score(
        candidate="namansethi1167",
        mask_local="n*******7",
    )
    assert score1 >= 80

    # Wrong start char
    score2 = _calculate_mask_match_score(
        candidate="swarajw1",
        mask_local="n*******7",
    )
    assert score2 == 0


@pytest.mark.asyncio
async def test_extract_real_pk():
    # Real profile extraction for namansethiiii
    data = _extract_profile_data("namansethiiii")
    assert data["pk"] == "45218786983"
    assert data["full_name"] == "Naman Sethi"
    assert data["follower_count"] >= 100


@pytest.mark.asyncio
async def test_probe_instagram_recovery_structure():
    res = await probe_instagram_recovery("namansethiiii", provided_mask="n*******7@gmail.com")
    assert res["status"] == "success"
    assert res["username"] == "namansethiiii"
    assert res["pk"] == "45218786983"
    assert res["full_name"] == "Naman Sethi"
    assert len(res["unmasked_candidates"]) > 0
    top = res["top_candidate"]
    assert top is not None
    assert top["confidence"] >= 80

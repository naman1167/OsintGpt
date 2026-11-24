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


@pytest.mark.asyncio
async def test_zero_ungrounded_guesses_policy():
    """Verify that if no mask is present, zero fake email candidates are generated."""
    res = await probe_instagram_recovery("swaraj_wattamwar1", auto_chain_holehe=False)
    assert res["status"] == "success"
    # When no mask is provided, candidates must be completely empty!
    assert res["unmasked_candidates"] == []
    assert res["top_candidate"] is None
    assert "Zero Ungrounded Guesses Policy" in res["markdown"]


@pytest.mark.asyncio
async def test_grounded_mask_unmasking_swaraj():
    """Verify that when a real mask is provided, candidates are strictly anchored."""
    mask = "s******1@gmail.com"
    res = await probe_instagram_recovery("swaraj_wattamwar1", provided_mask=mask, auto_chain_holehe=False)
    assert res["status"] == "success"
    assert len(res["unmasked_candidates"]) > 0

    top_emails = [c["email"] for c in res["unmasked_candidates"]]
    # Top rank should be handle or name dot format
    assert "swarajwattamwar1@gmail.com" in top_emails or "swaraj.wattamwar1@gmail.com" in top_emails

    for c in res["unmasked_candidates"]:
        cand_email = c["email"]
        local_part, domain = cand_email.split("@")
        assert local_part.startswith("s"), f"{cand_email} must start with 's'"
        assert local_part.endswith("1"), f"{cand_email} must end with '1'"
        assert domain == "gmail.com", f"{cand_email} domain must be 'gmail.com'"
        assert c["confidence"] >= 80

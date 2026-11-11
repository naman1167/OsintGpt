import pytest
from app.core.handle_mutation_engine import generate_handle_mutations, sweep_handle_mutations


def test_generate_handle_mutations_naman():
    mutations = generate_handle_mutations(
        base_handle="namansethiiii",
        full_name="Naman Sethi",
        known_hints=["1167", "mask: n*******7@gmail.com"],
    )

    assert len(mutations) > 0
    handles = [m["handle"] for m in mutations]

    # Verify stripped repeated trailing characters
    assert "namansethi" in handles

    # Verify name permutations with delimiters
    assert "naman.sethi" in handles or "naman_sethi" in handles or "nsethi" in handles

    # Verify clue number append
    assert "namansethi1167" in handles or "namansethi_1167" in handles

    # Verify prefix and suffix patterns
    assert any("real_" in h or "the_" in h or "_dev" in h for h in handles)

    # Verify sorting by confidence
    scores = [m["confidence"] for m in mutations]
    assert scores == sorted(scores, reverse=True)


@pytest.mark.asyncio
async def test_sweep_handle_mutations_mock():
    res = await sweep_handle_mutations(
        base_handle="namansethiiii",
        full_name="Naman Sethi",
        known_hints=["1167"],
        max_mutations_to_sweep=2,
    )

    assert res["status"] == "success"
    assert res["root_handle"] == "namansethiiii"
    assert "mutations_evaluated" in res
    assert "discovered_matches" in res
    assert "markdown" in res
    assert "### 🔀 AI Handle Mutation" in res["markdown"]

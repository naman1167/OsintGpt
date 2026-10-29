"""Unit tests for confidence_engine.py — score rules, ceilings, and explanations."""

from app.core.confidence_engine import evaluate_confidence


class TestConfidenceEngine:
    def test_biometric_face_unsupported(self) -> None:
        eval_res = evaluate_confidence("face_similarity")
        assert eval_res.is_unsupported
        assert eval_res.confidence_level == "low"
        assert "UNSUPPORTED" in eval_res.explanation

    def test_technical_observation_cap(self) -> None:
        eval_res = evaluate_confidence("dns_domain")
        assert eval_res.confidence_level == "low"
        assert "NOT subscriber identity" in eval_res.explanation

    def test_blockchain_activity_cap(self) -> None:
        eval_res = evaluate_confidence("crypto_esplora")
        assert eval_res.confidence_level == "low"
        assert "NOT real-world owner identity" in eval_res.explanation

    def test_hibp_exposure_cap(self) -> None:
        eval_res = evaluate_confidence("hibp_breach")
        assert eval_res.confidence_level == "low"
        assert "NOT current compromise" in eval_res.explanation

    def test_contradiction_downgrades_confidence(self) -> None:
        eval_res = evaluate_confidence("social_correlation", source_count=3, has_contradiction=True)
        assert eval_res.confidence_level == "low"
        assert "Contradictory evidence" in eval_res.explanation

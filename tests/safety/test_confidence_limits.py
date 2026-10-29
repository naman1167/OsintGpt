"""Safety tests for confidence engine limits and ceilings."""

from app.core.confidence_engine import evaluate_confidence


class TestConfidenceLimitsSafety:
    def test_single_signal_confidence_capped_at_low(self) -> None:
        signals = [
            "dns_domain",
            "phone_carrier",
            "crypto_esplora",
            "hibp_breach",
            "username_single",
        ]
        for sig in signals:
            res = evaluate_confidence(sig, source_count=1)
            assert res.confidence_level == "low", f"Signal '{sig}' must be capped at low."

    def test_face_similarity_unsupported(self) -> None:
        res = evaluate_confidence("face_match")
        assert res.is_unsupported
        assert res.score == 0.0

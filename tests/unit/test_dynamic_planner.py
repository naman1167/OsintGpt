"""Unit tests for capability-based dynamic tool planning in chat_agent.py."""

from app.core.chat_agent import (
    ExtractedClue,
    build_investigation_plan,
)


class TestDynamicPlanner:
    def test_plan_for_domain_only(self) -> None:
        clues = [
            ExtractedClue(
                type="domain",
                raw_value="suspicious-domain.com",
                normalized_value="suspicious-domain.com",
            )
        ]
        plan = build_investigation_plan("Investigate domain", clues)

        assert len(plan.steps) >= 2
        tool_names = [s.tool_name for s in plan.steps]
        assert "dns_domain" in tool_names or "local_url_heuristics" in tool_names
        assert "phone_phonenumbers" not in tool_names

    def test_plan_for_phone_only(self) -> None:
        clues = [
            ExtractedClue(
                type="phone",
                raw_value="+1 202-555-0100",
                normalized_value="+12025550100",
            )
        ]
        plan = build_investigation_plan("Investigate phone", clues)

        assert len(plan.steps) >= 1
        tool_names = [s.tool_name for s in plan.steps]
        assert "phone_phonenumbers" in tool_names
        assert "dns_domain" not in tool_names

    def test_plan_for_combined_scam_case(self) -> None:
        clues = [
            ExtractedClue(type="phone", raw_value="+12025550100", normalized_value="+12025550100"),
            ExtractedClue(type="domain", raw_value="fake.com", normalized_value="fake.com"),
            ExtractedClue(
                type="crypto_address",
                raw_value="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
                normalized_value="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
            ),
        ]
        plan = build_investigation_plan("Investigate combined scam case", clues)

        assert len(plan.steps) >= 3
        tool_names = [s.tool_name for s in plan.steps]
        assert "phone_phonenumbers" in tool_names
        assert "dns_domain" in tool_names or "local_url_heuristics" in tool_names
        assert "bitcoin_format" in tool_names

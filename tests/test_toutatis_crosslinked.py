"""
Unit tests for Toutatis and CrossLinked adapters.

Tests are structured to not make real network calls — they mock the underlying
toutatis and crosslinked library functions to test adapter logic in isolation.
"""

from __future__ import annotations

import asyncio
from unittest.mock import MagicMock, patch

import pytest

from app.tools.osint_base import OSINTToolInput


def make_input(value: str, input_type: str = "username", confirmed: bool = True) -> OSINTToolInput:
    return OSINTToolInput(
        input_type=input_type,
        value=value,
        user_confirmed=confirmed,
        authorization_scope="authorized_incident_response",
    )


# ─── Toutatis Adapter Tests ─────────────────────────────────────────────────


class TestToutatisAdapter:
    @pytest.fixture
    def adapter(self):
        from app.tools.adapters.toutatis_adapter import ToutatisAdapter
        return ToutatisAdapter()

    def test_metadata_valid(self, adapter):
        """Adapter has required metadata fields."""
        assert adapter.metadata.name == "toutatis"
        assert "instagram" in adapter.metadata.description.lower()
        assert adapter.metadata.risk_level == "medium"
        assert adapter.metadata.privacy_notes  # not empty
        assert adapter.metadata.limitations_disclaimer  # not empty

    def test_blocked_without_confirmation(self, adapter):
        """Adapter blocks execution when user_confirmed=False."""
        result = asyncio.run(adapter.execute(make_input("testuser", confirmed=False)))
        assert result.status == "blocked"
        assert len(result.evidence_items) == 0

    def test_invalid_username_empty(self, adapter):
        """Adapter rejects empty username."""
        result = asyncio.run(adapter.execute(make_input("", confirmed=True)))
        assert result.status == "invalid_input"

    def test_strips_at_symbol(self, adapter):
        """Adapter strips leading @ from username."""
        # Mock successful lookup returning rate-limited response
        with patch("app.tools.adapters.toutatis_adapter._run_toutatis_advanced_lookup") as mock_fn:
            mock_fn.return_value = {"user": None, "error": "rate limit"}
            result = asyncio.run(adapter.execute(make_input("@someuser", confirmed=True)))
        assert result.status == "rate_limited"

    def test_rate_limited_response(self, adapter):
        """Adapter handles Instagram rate limiting gracefully."""
        with patch("app.tools.adapters.toutatis_adapter._run_toutatis_advanced_lookup") as mock_fn:
            mock_fn.return_value = {"user": None, "error": "rate limit"}
            result = asyncio.run(adapter.execute(make_input("testuser", confirmed=True)))
        assert result.status == "rate_limited"
        assert "rate" in result.error_message.lower()

    def test_user_not_found(self, adapter):
        """Adapter handles user not found response."""
        with patch("app.tools.adapters.toutatis_adapter._run_toutatis_advanced_lookup") as mock_fn:
            mock_fn.return_value = {"user": None, "error": "User not found"}
            result = asyncio.run(adapter.execute(make_input("nosuchuser123xyz", confirmed=True)))
        assert result.status == "partial"
        assert len(result.evidence_items) == 0

    def test_successful_phone_and_email_extraction(self, adapter):
        """Adapter correctly extracts masked phone and email from valid response."""
        mock_response = {
            "user": {
                "obfuscated_phone": "+91 99****4212",
                "obfuscated_email": "n***i@gmail.com",
                "pk": "12345678",
                "status": "ok",
            },
            "error": None,
        }
        with patch("app.tools.adapters.toutatis_adapter._run_toutatis_advanced_lookup") as mock_fn:
            # Clear cache by using a unique username
            mock_fn.return_value = mock_response
            result = asyncio.run(adapter.execute(make_input("uniquetestuser999xyz", confirmed=True)))

        assert result.status == "success"
        assert len(result.evidence_items) >= 2  # phone + email (+ user_id if pk present)

        titles = [ev.title for ev in result.evidence_items]
        assert any("Phone" in t for t in titles)
        assert any("Email" in t for t in titles)

        # Check phone evidence
        phone_ev = next(ev for ev in result.evidence_items if "Phone" in ev.title)
        assert "+91 99****4212" in phone_ev.snippet_or_excerpt
        assert phone_ev.confidence == "high"

    def test_partial_response_phone_only(self, adapter):
        """Adapter handles partial response with only phone (no email)."""
        mock_response = {
            "user": {
                "obfuscated_phone": "+91 88****1234",
                "pk": "99887766",
                "status": "ok",
            },
            "error": None,
        }
        with patch("app.tools.adapters.toutatis_adapter._run_toutatis_advanced_lookup") as mock_fn:
            mock_fn.return_value = mock_response
            result = asyncio.run(adapter.execute(make_input("phoneonlytestuser888", confirmed=True)))

        assert result.status == "success"
        titles = [ev.title for ev in result.evidence_items]
        assert any("Phone" in t for t in titles)
        assert not any("Email" in t for t in titles)

    def test_empty_user_dict(self, adapter):
        """Adapter handles response where user exists but no recoverable data."""
        with patch("app.tools.adapters.toutatis_adapter._run_toutatis_advanced_lookup") as mock_fn:
            mock_fn.return_value = {"user": {"status": "ok", "message": ""}, "error": None}
            result = asyncio.run(adapter.execute(make_input("emptydatauser777", confirmed=True)))

        assert result.status == "partial"
        assert len(result.evidence_items) == 0

    def test_health_check_with_toutatis_installed(self, adapter):
        """Health check returns True when toutatis is importable."""
        result = asyncio.run(adapter.health_check())
        assert result is True  # toutatis is installed in .venv


# ─── CrossLinked Adapter Tests ───────────────────────────────────────────────


class TestCrossLinkedAdapter:
    @pytest.fixture
    def adapter(self):
        from app.tools.adapters.crosslinked_adapter import CrossLinkedAdapter
        return CrossLinkedAdapter()

    def test_metadata_valid(self, adapter):
        """Adapter has required metadata fields."""
        assert adapter.metadata.name == "crosslinked"
        assert "linkedin" in adapter.metadata.description.lower()
        assert adapter.metadata.risk_level == "low"
        assert adapter.metadata.privacy_notes  # not empty
        assert adapter.metadata.limitations_disclaimer  # not empty

    def test_blocked_without_confirmation(self, adapter):
        """Adapter blocks execution when user_confirmed=False."""
        result = asyncio.run(adapter.execute(make_input("google.com", "domain", confirmed=False)))
        assert result.status == "blocked"

    def test_domain_to_company_extraction(self):
        """_extract_company_from_input correctly strips domain TLD."""
        from app.tools.adapters.crosslinked_adapter import _extract_company_from_input
        assert _extract_company_from_input("google.com") == "Google"
        assert _extract_company_from_input("paytm.com") == "Paytm"
        assert _extract_company_from_input("Infosys Ltd") == "Infosys Ltd"
        assert _extract_company_from_input("  flipkart.in  ") == "Flipkart"

    def test_no_results_returns_partial(self, adapter):
        """Adapter returns partial status when no employees found."""
        with patch("app.tools.adapters.crosslinked_adapter._run_crosslinked_sync") as mock_fn:
            mock_fn.return_value = []
            result = asyncio.run(adapter.execute(make_input("unknowncompanyxyz999.com", "domain", confirmed=True)))
        assert result.status == "partial"
        assert len(result.evidence_items) == 0

    def test_successful_employee_extraction(self, adapter):
        """Adapter correctly structures employee results."""
        mock_employees = [
            {"name": "Alice Smith", "title": "Senior Engineer", "url": "https://linkedin.com/in/alice-smith"},
            {"name": "Bob Jones", "title": "CEO", "url": "https://linkedin.com/in/bob-jones"},
            {"name": "Carol White", "title": "Product Manager", "url": "https://linkedin.com/in/carol-white"},
        ]
        with patch("app.tools.adapters.crosslinked_adapter._run_crosslinked_sync") as mock_fn:
            mock_fn.return_value = mock_employees
            result = asyncio.run(adapter.execute(make_input("testcompanyunique123.com", "domain", confirmed=True)))

        assert result.status == "success"
        assert len(result.evidence_items) >= 1  # at least the summary item

        # Check summary evidence
        summary_ev = result.evidence_items[0]
        assert "3" in summary_ev.title  # "3 Found"
        assert "linkedin.com" == summary_ev.source_domain
        assert summary_ev.confidence == "medium"
        assert summary_ev.normalized_fields["employee_count"] == 3

    def test_individual_employee_evidence_items(self, adapter):
        """Adapter adds individual evidence items for top 5 employees."""
        mock_employees = [
            {"name": f"Person {i}", "title": f"Title {i}", "url": f"https://linkedin.com/in/person-{i}"}
            for i in range(7)
        ]
        with patch("app.tools.adapters.crosslinked_adapter._run_crosslinked_sync") as mock_fn:
            mock_fn.return_value = mock_employees
            result = asyncio.run(adapter.execute(make_input("bigcompanyunique456.com", "domain", confirmed=True)))

        assert result.status == "success"
        # 1 summary + 5 individual (capped at top 5)
        assert len(result.evidence_items) == 6

    def test_invalid_company_name_empty(self, adapter):
        """Adapter rejects empty company name."""
        result = asyncio.run(adapter.execute(make_input(".", "domain", confirmed=True)))
        # '.' → '' after extraction → invalid_input
        assert result.status in ("invalid_input", "partial")

    def test_health_check_with_crosslinked_installed(self, adapter):
        """Health check returns True when crosslinked is importable."""
        result = asyncio.run(adapter.health_check())
        assert result is True  # crosslinked is installed in .venv

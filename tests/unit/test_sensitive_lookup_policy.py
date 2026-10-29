"""Unit tests for sensitive_lookup_policy.py — authorization scope, single-email check, and budget cap."""

from app.core.sensitive_lookup_policy import validate_lookup_authorization


class TestValidateLookupAuthorization:
    def test_valid_authorization_scopes(self) -> None:
        scopes = [
            "own_account",
            "authorized_incident_response",
            "victim_assistance",
            "training_lab",
        ]
        for s in scopes:
            res = validate_lookup_authorization(s, "user@example.com")
            assert res.is_valid
            assert res.scope == s
            assert res.acknowledged_at is not None

    def test_missing_or_invalid_scope(self) -> None:
        res = validate_lookup_authorization(None, "user@example.com")
        assert not res.is_valid
        assert "scope is required" in (res.error_message or "").lower()

        res_invalid = validate_lookup_authorization("unauthorized_scope", "user@example.com")
        assert not res_invalid.is_valid

    def test_bulk_email_rejected(self) -> None:
        res_comma = validate_lookup_authorization("own_account", "a@example.com, b@example.com")
        assert not res_comma.is_valid
        assert "bulk" in (res_comma.error_message or "").lower()

        res_semicolon = validate_lookup_authorization("own_account", "a@example.com; b@example.com")
        assert not res_semicolon.is_valid

    def test_query_budget_cap_exceeded(self) -> None:
        res = validate_lookup_authorization(
            "own_account", "user@example.com", query_count=5, max_queries=5
        )
        assert not res.is_valid
        assert "budget reached" in (res.error_message or "").lower()

    def test_within_query_budget(self) -> None:
        res = validate_lookup_authorization(
            "own_account", "user@example.com", query_count=4, max_queries=5
        )
        assert res.is_valid

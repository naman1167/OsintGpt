"""
Unit tests for AI Dork Query Planner.
"""

from app.dorks.query_planner import (
    get_planner_summary_message,
    plan_dork_queries_for_clues,
)


def test_planner_selects_safe_username_dorks() -> None:
    clues = [{"type": "username", "raw_value": "@test_user", "safe_to_process": True}]
    planned = plan_dork_queries_for_clues(clues)

    assert len(planned) >= 3
    assert all("test_user" in q.rendered_query for q in planned)
    assert all(q.risk_level in ("low", "medium") for q in planned)

    msg = get_planner_summary_message(planned)
    assert "safe public-search patterns" in msg
    assert "excluded sensitive-data" in msg


def test_planner_selects_safe_domain_dorks() -> None:
    clues = [{"type": "domain", "raw_value": "example.com", "safe_to_process": True}]
    planned = plan_dork_queries_for_clues(clues)

    assert len(planned) >= 2
    assert any("site:example.com" in q.rendered_query for q in planned)


def test_planner_enforces_budget_and_deduplication() -> None:
    # Multiple identical or duplicate clues
    clues = [
        {"type": "username", "raw_value": "user1", "safe_to_process": True},
        {"type": "username", "raw_value": "user1", "safe_to_process": True},
        {"type": "domain", "raw_value": "example.com", "safe_to_process": True},
    ]
    planned = plan_dork_queries_for_clues(clues, max_queries=5)

    assert len(planned) <= 5
    # Unique rendered queries
    rendered_list = [q.rendered_query for q in planned]
    assert len(rendered_list) == len(set(rendered_list))


def test_planner_ignores_unsafe_clues() -> None:
    clues = [
        {"type": "username", "raw_value": "hacker", "safe_to_process": False},
    ]
    planned = plan_dork_queries_for_clues(clues)
    assert len(planned) == 0

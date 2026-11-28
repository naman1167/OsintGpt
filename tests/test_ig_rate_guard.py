"""Tests for InstagramRateGuard, Chrono-Rhythm Profiler, Closest Friends Ranker, and /api/ig/health."""

from fastapi.testclient import TestClient

from app.core.ig_rate_guard import InstagramRateGuard
from app.core.instagram_collector_ingest import (
    _compute_activity_rhythm,
    _rank_closest_friends,
)
from app.main import app


def test_rate_guard_cooldown_and_circuit_breaker():
    guard = InstagramRateGuard(max_scans_per_hour=2, min_gap_seconds=90, circuit_breaker_seconds=900)
    s0 = guard.get_health_status()
    assert s0["status"] == "SAFE"
    assert s0["safe_to_scan"] is True
    assert s0["scans_remaining"] == 2

    ok, _ = guard.try_acquire_scan("swaraj_wattamwar1")
    assert ok is True

    # Inter-scan cooldown should trigger after scan finishes
    s1 = guard.record_scan_finished(circuit_triggered=False)
    assert s1["status"] == "COOLDOWN"
    assert s1["safe_to_scan"] is False
    assert s1["cooldown_remaining_seconds"] > 0

    # Circuit breaker should override with CIRCUIT_OPEN
    s2 = guard.record_scan_finished(circuit_triggered=True, reason="HTTP 429")
    assert s2["status"] == "CIRCUIT_OPEN"
    assert s2["safe_to_scan"] is False
    assert s2["cooldown_remaining_seconds"] >= 895


def test_activity_rhythm_and_closest_friends():
    own_posts = [
        {"code": "P1", "taken_at": "2026-10-10T18:30:00+00:00"},  # 00:00 IST -> Late Night
        {"code": "P2", "taken_at": "2026-10-11T17:30:00+00:00"},  # 23:00 IST -> Late Night
    ]
    tagged = [
        {"code": "T1", "author": {"username": "bestie_one"}, "co_tagged_users": [{"username": "friend_two"}]},
    ]
    comments = [
        {"is_target": True, "author": "target_user", "post_author": "bestie_one", "created_at": 1760121000},
    ]
    highlights = {"tagged_companions": [{"username": "bestie_one"}]}

    rhythm = _compute_activity_rhythm(own_posts, tagged, comments)
    assert rhythm["total_events"] >= 2
    assert "Late Night" in rhythm["peak_window"]

    ranked = _rank_closest_friends(
        target_username="target_user",
        mutual_accounts=[{"username": "bestie_one"}],
        tagged_posts=tagged,
        mined_comments=comments,
        highlights_payload=highlights,
    )
    assert len(ranked) >= 1
    assert ranked[0]["username"] == "bestie_one"
    assert ranked[0]["score"] >= 10
    assert "Mutual" in ranked[0]["signals"]
    assert "Tagged Target" in ranked[0]["signals"]


def test_ig_health_endpoint():
    client = TestClient(app)
    resp = client.get("/api/chat/ig/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("SAFE", "COOLDOWN", "CIRCUIT_OPEN")
    assert "scans_limit" in data
    assert "cooldown_remaining_seconds" in data

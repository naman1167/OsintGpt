"""
Unit and integration tests for OsintGpt Ultimate Upgrade:
1. Persistent Chat History API (/api/chat/conversations GET and DELETE)
2. Standalone HTML Dossier Generator & Export API (format=html)
3. Interactive Location Map geocoding & map markers
4. Activity analytics & posting cadence distribution
5. D3 Force Network Graph payload generation
"""

import json
from unittest.mock import MagicMock
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import Case
from app.reports.exporter import generate_html_dossier
from app.core.engagement_analyzer import build_d3_network_payload
from app.core.instagram_chrono_locator import build_chrono_location_timeline, resolve_coordinates
from app.storage.repositories import conversation_repository as conv_repo

client = TestClient(app)


def test_resolve_coordinates():
    lat, lng = resolve_coordinates("Singapore Changi Airport")
    assert lat == 1.3521
    assert lng == 103.8198

    p_lat, p_lng = resolve_coordinates("Navi Mumbai, India")
    assert p_lat == 19.0330
    assert p_lng == 73.0297

    n_lat, n_lng = resolve_coordinates("Unknown random venue")
    assert n_lat is None
    assert n_lng is None


def test_build_chrono_location_timeline_markers_and_analytics():
    raw_posts = [
        {
            "shortcode": "post1",
            "taken_at": 1723083911,  # 2024-08-08 ~02:25 UTC
            "location": {"name": "Singapore"},
            "caption": "Exploring Singapore airport terminal",
            "image_url": "https://example.com/p1.jpg",
        },
        {
            "shortcode": "post2",
            "taken_at": 1723170311,
            "location": {"name": "Pune", "lat": 18.5204, "lng": 73.8567},
            "caption": "DO AI Meetup in Pune with @khamrj",
            "image_url": "https://example.com/p2.jpg",
        },
    ]

    res = build_chrono_location_timeline("swaraj_wattamwar1", raw_posts)
    assert res["username"] == "swaraj_wattamwar1"
    assert "map_markers" in res
    assert len(res["map_markers"]) >= 2

    # Check Singapore marker was geocoded
    sg_marker = next(m for m in res["map_markers"] if m["shortcode"] == "post1")
    assert sg_marker["lat"] == 1.3521
    assert sg_marker["lng"] == 103.8198

    # Check activity analytics
    assert "activity_analytics" in res
    act = res["activity_analytics"]
    assert len(act["hours_distribution"]) == 24
    assert len(act["days_distribution"]) == 7
    assert "inferred_peak_window" in act
    assert "inferred_dormant_window" in act


def test_build_d3_network_payload():
    tagged = [
        {"author": "lifew_ithsarthak", "co_tagged_users": ["actualonexyz", "khamrj"]},
    ]
    mined_comments = [
        {"post_author": "lifew_ithsarthak", "author": "swaraj_wattamwar1", "is_target": True, "text": "Quality day by day 📈"},
        {"post_author": "swaraj_wattamwar1", "author": "friend1", "is_target": False, "text": "Bhai mast photo!"},
    ]

    net = build_d3_network_payload(
        target_username="swaraj_wattamwar1",
        tagged_posts=tagged,
        mined_comments=mined_comments,
    )

    assert "nodes" in net
    assert "links" in net

    node_ids = {n["id"] for n in net["nodes"]}
    assert "swaraj_wattamwar1" in node_ids
    assert "lifew_ithsarthak" in node_ids
    assert "actualonexyz" in node_ids
    assert "friend1" in node_ids

    # Target node should have group 'target'
    target_node = next(n for n in net["nodes"] if n["id"] == "swaraj_wattamwar1")
    assert target_node["group"] == "target"

    # Link from target to uploader
    link_types = {l["type"] for l in net["links"]}
    assert "tagged_candid" in link_types
    assert "outbound_comment" in link_types


def test_generate_html_dossier():
    case = Case(id=99, title="Target: @swaraj_wattamwar1")
    custom_md = "# Investigation Dossier\n\nTarget is active in **Pune** and **Singapore**."
    html = generate_html_dossier(case, custom_markdown=custom_md)

    assert "<!DOCTYPE html>" in html
    assert "OSINT Intelligence Dossier" in html
    assert "Case ID: #99" in html
    assert "Target is active in" in html
    assert "@media print" in html


def test_conversations_api_list_and_delete():
    # 1. Create test conversation
    doc = conv_repo.create(title="Target: @pytest_user", initial_message="check @pytest_user")
    cid = doc["conversation_id"]

    # 2. GET /api/chat/conversations
    res = client.get("/api/chat/conversations")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    matching = [c for c in data if c["conversation_id"] == cid]
    assert len(matching) == 1
    assert matching[0]["title"] == "Target: @pytest_user"

    # 3. DELETE /api/chat/conversations/{cid}
    del_res = client.delete(f"/api/chat/conversations/{cid}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    # 4. Verify no longer in list
    res2 = client.get("/api/chat/conversations")
    matching2 = [c for c in res2.json() if c["conversation_id"] == cid]
    assert len(matching2) == 0


def test_export_html_api_endpoint():
    # Create conversation and populate report
    doc = conv_repo.create(title="Target: @export_test", initial_message="export test")
    cid = doc["conversation_id"]
    conv_repo.set_report(cid, {"summary": "Completed OSINT report", "markdown": "# Final Dossier Report"})

    res = client.post(f"/api/chat/conversations/{cid}/export", json={"format": "html"})
    assert res.status_code == 200
    payload = res.json()
    assert payload["format"] == "html"
    assert "<!DOCTYPE html>" in payload["content"]
    assert "OSINT Intelligence Dossier" in payload["content"]

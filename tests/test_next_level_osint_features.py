"""
Unit and Integration Tests for Next-Level OsintGpt Features:
1. WhatsApp & UPI Financial Handle Extraction
2. Chronological Travel Routes & Flight Mode Classification
3. AI Day-in-the-Life Narrative Synthesis
4. Multi-Platform 1-Click Profile Sweep
5. Multi-Target Cross-Correlation Engine
6. API Endpoints /api/chat/pivot and /api/chat/correlate
"""

import pytest
from fastapi.testclient import TestClient

from app.core.bio_extractor import extract_bio_entities, extract_regex_entities
from app.core.cross_correlation_engine import correlate_two_targets
from app.core.instagram_chrono_locator import (
    _haversine_distance_km,
    build_chrono_location_timeline,
    compute_travel_routes,
)
from app.core.multi_platform_pivot import probe_multi_platform_profiles
from app.core.narrative_generator import _build_deterministic_narrative, generate_day_in_the_life_narrative
from app.main import app

client = TestClient(app)


def test_bio_extractor_whatsapp_and_upi():
    """Verify extraction of WhatsApp links/numbers and Indian UPI handles."""
    sample_bio = (
        "Founder @techlabs. Contact on WhatsApp: wa.me/+919876543210 or email me at contact@startup.io. "
        "Pay via UPI: techlabs@okhdfcbank or founder@paytm. Telegram: t.me/tech_insider"
    )
    ext_links = ["https://linktr.ee/techlabs", "https://wa.me/919988776655"]

    entities = extract_regex_entities(sample_bio, ext_links)
    types = [e["type"] for e in entities]

    assert "upi_handle" in types
    assert "phone" in types
    assert "email" in types
    assert "username" in types

    upis = [e["value"] for e in entities if e["type"] == "upi_handle"]
    assert "techlabs@okhdfcbank" in upis
    assert "founder@paytm" in upis

    wa_phones = [e["value"] for e in entities if e.get("platform") == "whatsapp"]
    assert "+919876543210" in wa_phones
    assert "+919988776655" in wa_phones


def test_travel_routes_computation():
    """Verify chronological route vectorization and flight classification."""
    # Mumbai -> Singapore hop
    posts = [
        {
            "shortcode": "post_mumbai",
            "lat": 19.0760,
            "lng": 72.8777,
            "location_name": "Mumbai, India",
            "epoch": 1728740000,
            "taken_at_utc": "2026-10-12 10:00:00 UTC",
            "tagged_users": ["swaraj_wattamwar1"],
        },
        {
            "shortcode": "post_singapore",
            "lat": 1.3521,
            "lng": 103.8198,
            "location_name": "Singapore",
            "epoch": 1728770000,
            "taken_at_utc": "2026-10-12 18:20:00 UTC",
            "tagged_users": ["swaraj_wattamwar1", "harsh_mishra_187"],
        },
    ]

    routes = compute_travel_routes(posts)
    assert len(routes) == 1
    r = routes[0]
    assert r["origin_name"] == "Mumbai, India"
    assert r["destination_name"] == "Singapore"
    assert r["distance_km"] > 3000
    assert "Flight" in r["inferred_mode"]
    assert "harsh_mishra_187" in r["companions"]


def test_day_in_the_life_narrative_generator():
    """Verify narrative synthesis creates chapters and grounded facts."""
    posts = [
        {
            "shortcode": "p1",
            "epoch": 1728740000,
            "taken_at_utc": "2026-10-12 16:12:25 UTC",
            "location_name": "Singapore Airport",
            "tagged_users": [],
            "vision": {"scene_brief": "Target walking through airport terminal."},
            "post_url": "https://instagram.com/p/p1/",
        },
        {
            "shortcode": "p2",
            "epoch": 1728790000,
            "taken_at_utc": "2026-10-13 04:09:12 UTC",
            "location_name": "Marina Bay, Singapore",
            "tagged_users": ["harsh_mishra_187"],
            "vision": {"scene_brief": "Group photo with peers overlooking city skyline."},
            "post_url": "https://instagram.com/p/p2/",
        },
    ]
    companions = [{"username": "harsh_mishra_187", "count": 1}]
    locations = [{"location": "Singapore", "timestamp": "2026-10-12"}]

    narrative = _build_deterministic_narrative("swaraj_wattamwar1", posts, companions, locations)
    assert narrative["title"]
    assert len(narrative["chapters"]) >= 3
    assert "Chapter 1" in narrative["full_story"]
    assert "@harsh_mishra_187" in narrative["full_story"]


@pytest.mark.asyncio
async def test_multi_platform_pivot_probe():
    """Verify multi-platform sweep returns expected structure."""
    res = await probe_multi_platform_profiles("torvalds")
    assert res["username"] == "torvalds"
    assert res["total_probed"] >= 8
    assert isinstance(res["matches"], list)
    # GitHub for torvalds should be FOUND
    gh = next((m for m in res["matches"] if m["platform"] == "GitHub"), None)
    assert gh is not None
    assert gh["status"] == "FOUND"


def test_cross_correlation_engine():
    """Verify cross-correlation between two targets."""
    data_a = {
        "chrono_timeline": {
            "tagged_companions": [{"username": "lifew_ithsarthak"}],
            "posts": [{"tagged_users": ["lifew_ithsarthak", "harsh_mishra_187"]}],
            "location_history": [{"location": "Singapore"}, {"location": "Pune"}],
        }
    }
    data_b = {
        "chrono_timeline": {
            "tagged_companions": [{"username": "lifew_ithsarthak"}],
            "posts": [{"tagged_users": ["lifew_ithsarthak"]}],
            "location_history": [{"location": "Singapore"}],
        }
    }

    res = correlate_two_targets("swaraj_wattamwar1", "harsh_mishra_187", data_a, data_b)
    assert res["target_a"] == "swaraj_wattamwar1"
    assert res["target_b"] == "harsh_mishra_187"
    assert "lifew_ithsarthak" in res["mutual_companions"]
    assert "Singapore" in res["mutual_locations"]
    assert res["correlation_score"] > 30


def test_api_endpoints_pivot_and_correlate():
    """Verify the FastAPI HTTP endpoints for pivot and correlation."""
    # 1. Pivot endpoint
    resp_piv = client.get("/api/chat/pivot/github")
    assert resp_piv.status_code == 200
    piv_data = resp_piv.json()
    assert piv_data["username"] == "github"
    assert "matches" in piv_data

    # 2. Correlate endpoint
    resp_corr = client.post(
        "/api/chat/correlate",
        json={"target_a": "swaraj_wattamwar1", "target_b": "harsh_mishra_187"},
    )
    assert resp_corr.status_code == 200
    corr_data = resp_corr.json()
    assert "correlation_score" in corr_data
    assert "verdict" in corr_data

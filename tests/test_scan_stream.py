"""
Tests for the Realtime Streaming OSINT Scanner Endpoints.
"""

import json
import pytest
from starlette.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


def test_get_taxonomy_categories(client):
    response = client.get("/api/scan/categories")
    assert response.status_code == 200
    data = response.json()
    assert "categories" in data
    assert len(data["categories"]) == 12
    assert "major_social" in data["categories"]
    assert "tech_dev" in data["categories"]
    assert data["total_platforms"] >= 40


def test_scan_stream_post_sse(client):
    # Test POST /api/scan/stream
    payload = {"query": "testuser", "mode": "username", "depth": 1}
    with client.stream("POST", "/api/scan/stream", json=payload) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]

        events = []
        for line in response.iter_lines():
            if line and line.startswith("data:"):
                raw_json = line[len("data:"):].strip()
                event = json.loads(raw_json)
                events.append(event)
                # Break early after reading a few events to keep test fast
                if len(events) >= 5:
                    break

        assert len(events) >= 2
        event_types = [e["type"] for e in events]
        assert "queued" in event_types
        assert "start" in event_types

from fastapi.testclient import TestClient

from app.catalogue.tool_catalogue import (
    filter_catalogue_entries,
    get_all_catalogue_entries,
    get_all_categories,
    get_catalogue_entry,
)
from app.tools.registry import get_osint_tool_provider


def test_catalogue_entries_loaded() -> None:
    entries = get_all_catalogue_entries()
    assert len(entries) >= 25

    # Check verified adapters are present
    verified = [e for e in entries if e.integration_type == "verified_adapter"]
    verified_names = [v.name for v in verified]
    assert "google_cse" in verified_names
    assert "hunter_email_verifier" in verified_names
    assert "ipquery" in verified_names
    assert "libphonenumber" in verified_names
    assert "exiftool" in verified_names
    assert "imagehash" in verified_names
    assert "tesseract" in verified_names
    assert "face_quality" in verified_names
    assert "networkx_graph" in verified_names


def test_blocked_tools_recorded_safely() -> None:
    entry = get_catalogue_entry("social_mapper")
    assert entry is not None
    assert entry.integration_type == "blocked"
    assert "BLOCKED" in entry.notes
    assert entry.risk_level == "high"

    # Blocked tools must never be executable in registry
    assert get_osint_tool_provider("social_mapper") is None


def test_catalogue_filtering() -> None:
    # Filter by category
    phone_tools = filter_catalogue_entries(category="Phone validation and numbering metadata")
    assert len(phone_tools) >= 3
    assert all(t.category == "Phone validation and numbering metadata" for t in phone_tools)

    # Filter by integration type
    verified_tools = filter_catalogue_entries(integration_type="verified_adapter")
    assert all(t.integration_type == "verified_adapter" for t in verified_tools)

    # Filter by risk level
    low_risk = filter_catalogue_entries(risk_level="low")
    assert all(t.risk_level == "low" for t in low_risk)


def test_get_all_categories() -> None:
    cats = get_all_categories()
    assert "Public web search" in cats
    assert "Phone validation and numbering metadata" in cats
    assert "Image metadata and local forensics" in cats
    assert "Threat-intelligence reputation" in cats


def test_api_catalogue_endpoints(client: TestClient) -> None:
    # GET /api/catalogue
    resp = client.get("/api/catalogue")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 25

    # Filter via query params
    filtered_resp = client.get("/api/catalogue?integration_type=verified_adapter")
    assert filtered_resp.status_code == 200
    filtered_items = filtered_resp.json()
    assert all(i["integration_type"] == "verified_adapter" for i in filtered_items)

    # GET /api/catalogue/{tool_name}
    single_resp = client.get("/api/catalogue/ipquery")
    assert single_resp.status_code == 200
    tool = single_resp.json()
    assert tool["name"] == "ipquery"
    assert tool["integration_type"] == "verified_adapter"

    # GET 404 for invalid tool
    not_found_resp = client.get("/api/catalogue/non_existent_tool_123")
    assert not_found_resp.status_code == 404

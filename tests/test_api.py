from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import settings


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_create_case_success(client: TestClient) -> None:
    resp = client.post(
        "/api/cases",
        json={
            "title": "Test Investigation Case #1",
            "purpose": "Victim Assistance",
            "authorization_acknowledged": True,
            "notes": "Testing note fields",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Test Investigation Case #1"
    assert data["status"] == "active"
    assert data["authorization_acknowledged"] is True


def test_create_case_refusal(client: TestClient) -> None:
    resp = client.post(
        "/api/cases",
        json={"title": "Unauthorized Case", "purpose": "Test", "authorization_acknowledged": False},
    )
    assert resp.status_code == 400
    assert "consent acknowledgement is required" in resp.json()["detail"]


def test_add_input_and_security(client: TestClient) -> None:
    # Initialize a case
    case_resp = client.post(
        "/api/cases",
        json={
            "title": "Input Case",
            "purpose": "Incident Response",
            "authorization_acknowledged": True,
        },
    )
    case_id = case_resp.json()["id"]

    # Valid username input
    inp_resp = client.post(
        f"/api/cases/{case_id}/inputs",
        json={"type": "username", "original_value": "@scammer_bob_419"},
    )
    assert inp_resp.status_code == 201
    assert inp_resp.json()["normalized_value"] == "scammer_bob_419"

    # Password token security block
    block_resp = client.post(
        f"/api/cases/{case_id}/inputs",
        json={"type": "notes", "original_value": "Cookie: sessionid=abc123xyz"},
    )
    assert block_resp.status_code == 400
    assert "Security violation" in block_resp.json()["detail"]


def test_run_investigation_and_evidence_flow(client: TestClient, db_session: Session) -> None:
    # Set search provider to mock for this run
    settings.SEARCH_PROVIDER = "mock"

    case_resp = client.post(
        "/api/cases",
        json={
            "title": "Mock Investigation Run",
            "purpose": "Victim Assistance",
            "authorization_acknowledged": True,
        },
    )
    case_id = case_resp.json()["id"]

    # Add mock user
    client.post(
        f"/api/cases/{case_id}/inputs",
        json={"type": "username", "original_value": "scammer_bob_419"},
    )

    # Trigger orchestrator run
    run_resp = client.post(f"/api/cases/{case_id}/run")
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    assert run_data["status"] in ("success", "partial")
    assert run_data["query_count"] > 0

    # Retrieve and verify evidence board
    ev_resp = client.get(f"/api/cases/{case_id}/evidence")
    assert ev_resp.status_code == 200
    ev_list = ev_resp.json()
    assert len(ev_list) > 0

    ev_item = ev_list[0]
    assert ev_item["status"] == "unverified_lead"
    assert ev_item["confidence"] == "low"
    assert ev_item["verification_status"] == "unverified"

    # Verify evidence item
    verify_resp = client.post(f"/api/cases/{case_id}/verify/{ev_item['id']}")
    assert verify_resp.status_code == 200
    verified_item = verify_resp.json()
    assert verified_item["verification_status"] == "verified"
    assert verified_item["confidence"] == "medium"  # Username-only matches are capped at medium

    # Reject evidence item
    reject_resp = client.post(f"/api/cases/{case_id}/reject/{ev_item['id']}")
    assert reject_resp.status_code == 200
    rejected_item = reject_resp.json()
    assert rejected_item["verification_status"] == "rejected"
    assert rejected_item["confidence"] == "low"


def test_export_report_flow(client: TestClient) -> None:
    case_resp = client.post(
        "/api/cases",
        json={
            "title": "Reporting Case",
            "purpose": "Victim Assistance",
            "authorization_acknowledged": True,
        },
    )
    case_id = case_resp.json()["id"]

    # Export markdown
    rep_md = client.get(f"/api/cases/{case_id}/report?format=markdown")
    assert rep_md.status_code == 200
    assert rep_md.json()["format"] == "markdown"
    assert "No result means only that no result was found" in rep_md.json()["content"]

    # Export JSON
    rep_json = client.get(f"/api/cases/{case_id}/report?format=json")
    assert rep_json.status_code == 200
    assert "case_info" in rep_json.json()
    assert rep_json.json()["case_info"]["id"] == case_id

"""
OpenTrace Local — API Endpoints Integration Tests.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_api_root_and_health(client: AsyncClient) -> None:
    res = await client.get("/")
    assert res.status_code == 200
    data = res.json()
    assert data["app"] == "OpenTrace Local"
    assert data["status"] == "online"

    health = await client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"


@pytest.mark.asyncio
async def test_investigation_crud_lifecycle(client: AsyncClient) -> None:
    # 1. Create investigation
    create_payload = {
        "name": "Synthetic Test Case 2026",
        "purpose": "scam_evidence_collection",
        "authorization_acknowledged": True,
        "initial_indicators": [
            {
                "type": "username",
                "raw_value": "fraudtrace_dork_demo_2026",
                "notes": "Synthetic handle",
            }
        ],
    }
    res = await client.post("/api/investigations", json=create_payload)
    assert res.status_code == 200
    inv = res.json()
    inv_id = inv["id"]
    assert inv["name"] == "Synthetic Test Case 2026"
    assert inv["indicators_count"] == 1

    # 2. List investigations
    list_res = await client.get("/api/investigations")
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1

    # 3. Add second indicator
    ind_res = await client.post(
        f"/api/investigations/{inv_id}/indicators",
        json={"type": "domain", "raw_value": "fake-scam-bank.com", "notes": "Phishing site"},
    )
    assert ind_res.status_code == 200
    assert ind_res.json()["normalized_value"] == "fake-scam-bank.com"

    # 4. Get scan plan for Local-tools scan
    plan_res = await client.get(
        f"/api/investigations/{inv_id}/scans/plan?scan_mode=Local-tools+scan"
    )
    assert plan_res.status_code == 200
    plan = plan_res.json()
    assert plan["scan_mode"] == "Local-tools scan"
    assert plan["total_steps"] >= 1

    # 5. List providers and dynamic statuses
    provs_res = await client.get("/api/providers")
    assert provs_res.status_code == 200
    provs = provs_res.json()
    assert len(provs) >= 6
    provider_ids = [p["id"] for p in provs]
    assert "exiftool" in provider_ids
    assert "sherlock" in provider_ids
    assert "maigret" in provider_ids
    assert "wayback" in provider_ids
    assert "virustotal" in provider_ids
    assert "urlscan" in provider_ids

    # 6. Delete investigation
    del_res = await client.delete(f"/api/investigations/{inv_id}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

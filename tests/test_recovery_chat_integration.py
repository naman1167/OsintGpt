import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.storage.repositories import conversation_repository as conv_repo

client = TestClient(app)


def test_recovery_chat_interception():
    # 1. Create conversation with target handle
    doc = conv_repo.create(title="Target: @swaraj_wattamwar1", initial_message="check @swaraj_wattamwar1")
    cid = doc["conversation_id"]

    # 2. Send the exact phrase user asked:
    # "reswet password endpoint se masked number ya guessed email toh bataa"
    res = client.post(
        f"/api/chat/conversations/{cid}/messages",
        json={"content": "reswet password endpoint se masked number ya guessed email toh bataa"},
    )
    assert res.status_code == 200
    data = res.json()

    # 3. Verify recovery_telemetry is returned in response envelope
    assert "recovery_telemetry" in data
    rec = data["recovery_telemetry"]
    assert rec["status"] == "success"
    assert rec["username"] == "swaraj_wattamwar1"
    assert rec["pk"] == "67138011694"
    assert len(rec["unmasked_candidates"]) > 0
    assert data.get("open_tab") == "footprint"

import io
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.storage.repositories import conversation_repository as conv_repo

client = TestClient(app)


def test_chat_handle_mutation_routing():
    # 1. Create conversation with target handle
    doc = conv_repo.create(title="Target: @namansethiiii", initial_message="check @namansethiiii")
    cid = doc["conversation_id"]

    # 2. Trigger mutation intent
    msg_resp = client.post(
        f"/api/chat/conversations/{cid}/messages",
        json={"content": "hunt username variants and mutate handle for @namansethiiii"},
    )
    assert msg_resp.status_code == 200
    data = msg_resp.json()

    assert "handle_mutations" in data
    mut = data["handle_mutations"]
    assert mut["status"] == "success"
    assert mut["root_handle"] == "namansethiiii"
    assert len(mut["mutations_evaluated"]) > 0


def test_chat_facial_biometric_routing():
    # 1. Create conversation with target handle
    doc = conv_repo.create(title="Target: @namansethiiii", initial_message="check @namansethiiii")
    cid = doc["conversation_id"]

    # 2. Trigger biometric intent
    msg_resp = client.post(
        f"/api/chat/conversations/{cid}/messages",
        json={"content": "compare face and match biometric photos for @namansethiiii"},
    )
    assert msg_resp.status_code == 200
    data = msg_resp.json()

    assert "facial_biometrics" in data
    bio = data["facial_biometrics"]
    assert bio["status"] == "success"
    assert "match_confidence" in bio
    assert "reference_thumbnail" in bio

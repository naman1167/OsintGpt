import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Conversation, ChatMessage, InvestigationBranch, TargetInput
from app.storage.repositories import conversation_repository as conv_repo
from app.storage.repositories import message_repository as msg_repo


def test_sqlite_conversation_and_message_persistence(db_session: Session):
    """Verify conversations and chat messages persist directly in SQLite."""
    # 1. Create conversation via repository
    conv = conv_repo.create(
        title="Test Case Investigation",
        purpose="Victim Assistance",
        initial_message="Investigate user @alice",
        phase="extracting",
        db=db_session,
    )
    cid = conv["conversation_id"]

    # 2. Add messages to conversation
    msg1 = msg_repo.add_message(
        cid,
        "user",
        "Investigate user @alice",
        message_type="initial",
        metadata={"target": "alice"},
        db=db_session,
    )
    msg2 = msg_repo.add_message(
        cid,
        "ai",
        "Identified target: @alice. Investigation plan ready.",
        message_type="plan",
        metadata={"steps": 3},
        db=db_session,
    )

    # 3. Query directly from database session to ensure persistence on disk
    db_conv = db_session.query(Conversation).filter(Conversation.id == cid).first()
    assert db_conv is not None
    assert db_conv.title == "Test Case Investigation"

    db_msgs = (
        db_session.query(ChatMessage)
        .filter(ChatMessage.conversation_id == cid)
        .order_by(ChatMessage.id.asc())
        .all()
    )
    assert len(db_msgs) == 2
    assert db_msgs[0].role == "user"
    assert db_msgs[0].content == "Investigate user @alice"
    assert db_msgs[1].role == "ai"

    # 4. Clear in-memory cache and ensure list_by_conversation rehydrates from SQLite
    msg_repo._mem_store.clear()
    rehydrated_msgs = msg_repo.list_by_conversation(cid, db=db_session)
    assert len(rehydrated_msgs) == 2
    assert rehydrated_msgs[0]["content"] == "Investigate user @alice"
    assert rehydrated_msgs[0]["metadata"]["target"] == "alice"


def test_pivot_investigation_endpoint_and_branch_chaining(client: TestClient, db_session: Session):
    """Verify POST /api/chat/conversations/{id}/pivot links branches and generates targeted plan."""
    # 1. Start a conversation
    start_resp = client.post(
        "/api/chat/conversations",
        json={"initial_message": "Find info on @naman1167", "title": "Naman Case"},
    )
    assert start_resp.status_code == 200
    start_data = start_resp.json()
    cid = start_data["conversation_id"]

    # 2. Call Pivot endpoint
    pivot_resp = client.post(
        f"/api/chat/conversations/{cid}/pivot",
        json={
            "pivot_target": "namansethiiii",
            "target_type": "username",
            "parent_target": "naman1167",
            "parent_platform": "instagram",
            "reason": "Discovered Instagram account via Sherlock",
        },
    )
    assert pivot_resp.status_code == 200
    pivot_data = pivot_resp.json()

    assert pivot_data["is_pivot"] is True
    assert pivot_data["pivot_info"]["pivot_target"] == "namansethiiii"
    assert pivot_data["pivot_info"]["parent_target"] == "naman1167"
    assert pivot_data["pivot_info"]["hop_number"] >= 2

    # Clues in pivot response must contain the new target
    clue_vals = [c["value"] for c in pivot_data.get("clues", [])]
    assert "namansethiiii" in clue_vals

    # Plan steps should target namansethiiii
    plan_steps = pivot_data.get("plan", {}).get("steps", [])
    assert len(plan_steps) > 0

    # 3. Verify InvestigationBranch created in database
    branch = (
        db_session.query(InvestigationBranch)
        .filter(InvestigationBranch.entity_value == "namansethiiii")
        .first()
    )
    assert branch is not None
    assert branch.parent_branch_id == "naman1167"
    assert branch.action == "pivot_deep_scan"
    assert branch.depth >= 2

    # 4. Verify conversation history endpoint
    hist_resp = client.get(f"/api/chat/conversations/{cid}/history")
    assert hist_resp.status_code == 200
    hist_data = hist_resp.json()

    assert len(hist_data["messages"]) >= 2
    # One of the messages should be a pivot message
    pivot_msgs = [m for m in hist_data["messages"] if m.get("message_type") == "pivot"]
    assert len(pivot_msgs) >= 1
    assert "namansethiiii" in pivot_msgs[0]["content"]

    # Branches in history
    assert len(hist_data["branches"]) >= 1
    assert hist_data["branches"][0]["entity_value"] == "namansethiiii"

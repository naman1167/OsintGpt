"""
OpenTrace Local — CAPTCHA Human-in-the-Loop Challenges API Router.

Provides endpoints for listing pending challenges, launching browser verification sessions,
streaming live frames over WebSocket, submitting manual answers for static image CAPTCHAs,
and cancelling/skipping challenged sources.
"""

from __future__ import annotations

import asyncio
import base64
import datetime
import logging
from typing import Any

from fastapi import (
    APIRouter,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)

from app.db import get_db
from app.schemas.challenge import (
    ChallengeResolveRequest,
    ChallengeResponse,
)
from app.security.human_verification import (
    close_session,
    create_human_verification_session,
    get_active_session,
    resume_paused_request,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/investigations/{investigation_id}/challenges", tags=["challenges"])


@router.get("", response_model=list[ChallengeResponse])
async def list_challenges(investigation_id: str) -> list[dict[str, Any]]:
    """Lists pending and active human verification challenges for an investigation."""
    db = await get_db()
    cursor = db.challenges.find({"investigation_id": investigation_id}).sort("created_at", -1)
    results = []
    async for doc in cursor:
        doc["id"] = doc.get("id", str(doc.get("_id")))
        results.append(doc)
    return results


@router.post("/{challenge_id}/open-session", response_model=dict[str, Any])
async def open_verification_session(
    investigation_id: str,
    challenge_id: str,
) -> dict[str, Any]:
    """
    Launches a real, visible or streamable browser session for the human operator
    to complete the CAPTCHA challenge directly on the target site.
    """
    db = await get_db()
    challenge = await db.challenges.find_one(
        {"_id": challenge_id, "investigation_id": investigation_id}
    )
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")

    target_url = challenge.get("target_url")
    if not target_url:
        raise HTTPException(status_code=400, detail="Challenge does not have a valid target URL")

    # Start Playwright session (enforces single active session per investigation)
    try:
        session = await create_human_verification_session(
            investigation_id=investigation_id,
            challenge_id=challenge_id,
            target_url=target_url,
            timeout_seconds=120,
        )
        return {
            "status": "session_started",
            "challenge_id": challenge_id,
            "target_url": target_url,
            "session_status": session.status,
        }
    except Exception as exc:
        logger.error("Failed to launch verification session: %s", exc)
        raise HTTPException(status_code=500, detail=f"Failed to start browser session: {exc}")


@router.websocket("/{challenge_id}/stream")
async def stream_verification_session(
    websocket: WebSocket,
    investigation_id: str,
    challenge_id: str,
) -> None:
    """
    WebSocket endpoint streaming live PNG frame snapshots to the frontend UI
    and accepting human operator mouse/keyboard input events.
    """
    await websocket.accept()
    session = await get_active_session(challenge_id)

    if not session:
        await websocket.send_json({"error": "No active browser session found for challenge"})
        await websocket.close()
        return

    async def send_frames() -> None:
        while True:
            if session.status in ("resolved", "timeout"):
                await websocket.send_json({"status": session.status})
                break

            frame_bytes = await session.capture_frame()
            if frame_bytes:
                b64_frame = base64.b64encode(frame_bytes).decode("utf-8")
                try:
                    await websocket.send_json(
                        {
                            "type": "frame",
                            "data": f"data:image/png;base64,{b64_frame}",
                            "status": session.status,
                        }
                    )
                except Exception:
                    break
            await asyncio.sleep(0.5)

    frame_task = asyncio.create_task(send_frames())

    try:
        while True:
            data = await websocket.receive_json()
            # Receive input event from human operator
            if isinstance(data, dict):
                await session.dispatch_input(data)
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected for challenge %s stream", challenge_id)
    except Exception as exc:
        logger.debug("WebSocket error in challenge stream: %s", exc)
    finally:
        frame_task.cancel()


@router.post("/{challenge_id}/resolve", response_model=dict[str, Any])
async def resolve_challenge(
    investigation_id: str,
    challenge_id: str,
    req: ChallengeResolveRequest | None = None,
) -> dict[str, Any]:
    """
    Resolves a human verification challenge:
    - For simple static image CAPTCHAs: receives human manual text answer.
    - For browser-relay CAPTCHAs: checks resolution status and triggers single request resume.
    """
    db = await get_db()
    challenge = await db.challenges.find_one(
        {"_id": challenge_id, "investigation_id": investigation_id}
    )
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")

    challenge_type = challenge.get("challenge_type")
    now_str = datetime.datetime.now(datetime.UTC).isoformat()

    if challenge_type == "static_image":
        manual_answer = req.manual_answer if req else None
        if not manual_answer:
            raise HTTPException(status_code=400, detail="manual_answer required for static image CAPTCHA")

        # Mark challenge as resolved with manual answer
        await db.challenges.update_one(
            {"_id": challenge_id},
            {
                "$set": {
                    "status": "resolved",
                    "manual_answer": manual_answer.strip(),
                    "resolved_at": now_str,
                }
            },
        )

        # Audit event
        await db.audit_events.insert_one(
            {
                "investigation_id": investigation_id,
                "event_type": "human_verification_completed_by_operator",
                "challenge_id": challenge_id,
                "challenge_type": "static_image",
                "timestamp": now_str,
            }
        )

        return {
            "status": "resolved",
            "challenge_id": challenge_id,
            "message": "Manual verification answer accepted. Resuming scan.",
        }

    # Browser relay challenge
    session = await get_active_session(challenge_id)
    if session and session.status == "resolved":
        await close_session(challenge_id)
    else:
        # Check database record status if session already finished
        if challenge.get("status") != "resolved":
            raise HTTPException(
                status_code=400,
                detail="Challenge is not yet resolved by the human operator",
            )

    # Resume the single paused request with session cookies/user-agent
    resume_result = await resume_paused_request(challenge_id)
    return {
        "status": "resolved",
        "challenge_id": challenge_id,
        "resume_result": resume_result,
    }


@router.post("/{challenge_id}/cancel", response_model=dict[str, Any])
async def cancel_challenge(
    investigation_id: str,
    challenge_id: str,
) -> dict[str, Any]:
    """
    Cancels/abandons a challenge. Marks the source as 'blocked_by_challenge' and
    allows the rest of the scan to proceed without it.
    """
    db = await get_db()
    res = await db.challenges.find_one_and_update(
        {"_id": challenge_id, "investigation_id": investigation_id},
        {
            "$set": {
                "status": "blocked_by_challenge",
                "cancelled_at": datetime.datetime.now(datetime.UTC).isoformat(),
            }
        },
        return_document=True,
    )
    if not res:
        raise HTTPException(status_code=404, detail="Challenge not found")

    # Close any active browser session
    await close_session(challenge_id)

    # Audit event
    await db.audit_events.insert_one(
        {
            "investigation_id": investigation_id,
            "event_type": "human_verification_cancelled_by_operator",
            "challenge_id": challenge_id,
            "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        }
    )

    return {
        "status": "blocked_by_challenge",
        "challenge_id": challenge_id,
        "message": "Source verification skipped. Continuing scan with remaining providers.",
    }

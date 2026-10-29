"""
OpenTrace Local — CAPTCHA Human-in-the-Loop Challenge Schemas.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class ChallengeStatus(str, Enum):
    AWAITING_HUMAN_VERIFICATION = "awaiting_human_verification"
    RESOLVED = "resolved"
    BLOCKED_BY_CHALLENGE = "blocked_by_challenge"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class ChallengeType(str, Enum):
    BROWSER_RELAY = "browser_relay"
    STATIC_IMAGE = "static_image"


class ChallengeResponse(BaseModel):
    id: str
    investigation_id: str
    provider: str
    challenge_type: str
    status: str
    target_url: str | None = None
    challenge_image_base64: str | None = None
    created_at: str
    expires_at: str | None = None
    resolved_at: str | None = None


class ChallengeResolveRequest(BaseModel):
    manual_answer: str | None = None


class InputEvent(BaseModel):
    type: str = Field(..., description="click, move, type, keydown, keyup, scroll")
    x: float | None = None
    y: float | None = None
    button: str | None = "left"
    key: str | None = None
    text: str | None = None
    delta_y: float | None = None

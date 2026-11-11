"""Production security helpers: signed workspace isolation, admin auth, rate limiting, and headers."""

from __future__ import annotations

import base64
import contextvars
import hashlib
import hmac
import os
import secrets
import threading
import time
import uuid
from collections import deque
from typing import Callable

from fastapi import HTTPException, Request, Response, status

from app.config import settings

WORKSPACE_COOKIE_NAME = "og_ws"
_COOKIE_MAX_AGE = 60 * 60 * 24 * 30  # 30 days
_EPHEMERAL_HMAC_SECRET = secrets.token_hex(32)

# Per-workspace Instagram session store (avoids leaking visitor cookies via .env in production)
_WORKSPACE_IG_SESSIONS: dict[str, str] = {}
_IG_LOCK = threading.Lock()
_CURRENT_WORKSPACE_IG: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "og_current_workspace_ig", default=None
)


def _cookie_secret() -> bytes:
    secret = (
        getattr(settings, "WORKSPACE_COOKIE_SECRET", None)
        or getattr(settings, "ADMIN_TOKEN", None)
        or _EPHEMERAL_HMAC_SECRET
    )
    return secret.encode("utf-8")


def sign_workspace_id(workspace_id: str) -> str:
    """Create an HMAC-signed workspace cookie value."""
    sig = hmac.new(_cookie_secret(), workspace_id.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"{workspace_id}.{sig}"


def verify_workspace_token(token: str | None) -> str | None:
    """Verify a signed workspace token and return the underlying workspace ID if valid."""
    if not token or "." not in token:
        return None
    ws_id, sig = token.rsplit(".", 1)
    if not ws_id.startswith("ws_") or len(sig) != 24:
        return None
    expected_sig = hmac.new(_cookie_secret(), ws_id.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    if hmac.compare_digest(sig, expected_sig):
        return ws_id
    return None


def new_workspace_id() -> str:
    """Generate a fresh opaque workspace identifier."""
    return f"ws_{uuid.uuid4().hex}"


def get_workspace_id(request: Request) -> str | None:
    """Return the active workspace ID bound to the request."""
    return getattr(request.state, "workspace_id", None)


def set_workspace_ig_session(workspace_id: str | None, session_id: str) -> None:
    """Bind an Instagram session cookie strictly to one workspace for the active process."""
    clean_id = session_id.strip()
    if not clean_id:
        return
    if workspace_id:
        with _IG_LOCK:
            _WORKSPACE_IG_SESSIONS[workspace_id] = clean_id
    _CURRENT_WORKSPACE_IG.set(clean_id)


def get_workspace_ig_session(workspace_id: str | None) -> str | None:
    if not workspace_id:
        return None
    with _IG_LOCK:
        return _WORKSPACE_IG_SESSIONS.get(workspace_id)


def get_effective_instagram_session(explicit_session_id: str | None = None) -> str:
    """Resolve Instagram session token preferring request/workspace scope over global config."""
    if explicit_session_id and explicit_session_id.strip():
        return explicit_session_id.strip()
    scoped = _CURRENT_WORKSPACE_IG.get()
    if scoped:
        return scoped
    return (
        getattr(settings, "INSTAGRAM_SESSION_ID", None)
        or os.getenv("INSTAGRAM_SESSION_ID")
        or getattr(settings, "OSINTGRAM_SESSION_ID", None)
        or os.getenv("OSINTGRAM_SESSION_ID")
        or ""
    ).strip()


def extract_client_ip(request: Request) -> str:
    """Extract caller IP safely honoring reverse-proxy X-Forwarded-For headers."""
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        candidate = xff.split(",")[0].strip()
        if candidate:
            return candidate
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class SlidingWindowRateLimiter:
    """Lightweight thread-safe in-memory per-IP rate limiter."""

    def __init__(self, limit_provider: Callable[[], int], window_seconds: int = 60) -> None:
        self._limit_provider = limit_provider
        self._window = window_seconds
        self._buckets: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> tuple[bool, int]:
        if not getattr(settings, "RATE_LIMIT_ENABLED", True):
            return True, 0
        max_reqs = max(1, int(self._limit_provider()))
        now = time.monotonic()
        cutoff = now - self._window
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= max_reqs:
                retry_after = max(1, int(self._window - (now - bucket[0])) + 1)
                return False, retry_after
            bucket.append(now)
            # Opportunistically prune empty buckets if map grows large
            if len(self._buckets) > 2048:
                stale = [k for k, q in self._buckets.items() if not q or q[-1] < cutoff]
                for k in stale:
                    self._buckets.pop(k, None)
        return True, 0


_expensive_limiter = SlidingWindowRateLimiter(
    limit_provider=lambda: getattr(settings, "RATE_LIMIT_RPM", 30),
    window_seconds=60,
)


def rate_limit_expensive(request: Request) -> None:
    """FastAPI dependency enforcing rate limits on compute/API-intensive endpoints."""
    ip = extract_client_ip(request)
    ws_id = get_workspace_id(request) or ip
    allowed, retry_after = _expensive_limiter.check(f"{ip}:{ws_id}")
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait briefly before running another probe.",
            headers={"Retry-After": str(retry_after)},
        )


def require_admin(request: Request) -> None:
    """Protect /admin/*, /cases/*, and case management routes using ADMIN_TOKEN."""
    expected = (getattr(settings, "ADMIN_TOKEN", None) or "").strip()
    is_prod = getattr(settings, "APP_ENV", "development").lower() == "production"

    if not expected:
        if not is_prod:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative routes are disabled unless ADMIN_TOKEN is configured.",
        )

    header_token = request.headers.get("x-admin-token", "").strip()
    if header_token and hmac.compare_digest(header_token, expected):
        return

    auth_header = request.headers.get("authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        bearer_token = auth_header[7:].strip()
        if bearer_token and hmac.compare_digest(bearer_token, expected):
            return

    if auth_header.lower().startswith("basic "):
        b64_part = auth_header[6:].strip()
        try:
            decoded = base64.b64decode(b64_part).decode("utf-8")
            _, _, password = decoded.partition(":")
            if password and hmac.compare_digest(password, expected):
                return
        except Exception:
            pass

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing admin credentials.",
        headers={"WWW-Authenticate": 'Basic realm="OsintGpt Admin"'},
    )


def apply_security_headers(response: Response) -> None:
    """Attach baseline HTTP security headers without breaking Leaflet/Chart/D3 scripts."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")


def bind_workspace_cookie(request: Request) -> tuple[str, bool]:
    """Resolve existing valid workspace ID or mint a new one. Returns (workspace_id, should_set_cookie)."""
    raw_cookie = request.cookies.get(WORKSPACE_COOKIE_NAME)
    verified = verify_workspace_token(raw_cookie)
    if verified:
        return verified, False
    return new_workspace_id(), True


def is_https_request(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto", "").lower()
    return proto == "https" or request.url.scheme == "https"


def set_workspace_cookie_on_response(request: Request, response: Response, workspace_id: str) -> None:
    response.set_cookie(
        key=WORKSPACE_COOKIE_NAME,
        value=sign_workspace_id(workspace_id),
        max_age=_COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=is_https_request(request),
        path="/",
    )


def bind_ig_session_context(workspace_id: str | None) -> contextvars.Token[str | None]:
    return _CURRENT_WORKSPACE_IG.set(get_workspace_ig_session(workspace_id))


def reset_ig_session_context(token: contextvars.Token[str | None]) -> None:
    _CURRENT_WORKSPACE_IG.reset(token)

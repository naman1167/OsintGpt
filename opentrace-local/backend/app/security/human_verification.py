"""
OpenTrace Local — Browser-Based CAPTCHA Human Verification Session & Relay Engine.

Launches a real, visible/streamable browser session scoped to a single target URL,
so the authorized human user can complete any CAPTCHA/challenge themselves in the UI.

STRICT SAFETY & PRIVACY RULES:
- No automated solving, ML solvers, token injection, or OCR occurs.
- No script clicks CAPTCHA checkboxes or selects images.
- Cookies/tokens obtained are used ONLY once to resume the single paused request.
- Cookies are discarded immediately after single use and never stored long-term.
- Only one active verification session per investigation at a time.
"""

from __future__ import annotations

import asyncio
import datetime
import logging
from typing import Any

import httpx

try:
    from playwright.async_api import Browser, BrowserContext, Page, Playwright, async_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    Browser = Any  # type: ignore[misc, assignment]
    BrowserContext = Any  # type: ignore[misc, assignment]
    Page = Any  # type: ignore[misc, assignment]
    Playwright = Any  # type: ignore[misc, assignment]
    async_playwright = None

from app.db import get_db

logger = logging.getLogger(__name__)

# Active session registry: challenge_id -> HumanVerificationSession
_active_sessions: dict[str, HumanVerificationSession] = {}
_session_lock = asyncio.Lock()


class HumanVerificationSession:
    """
    Launches a real, visible (or remotely-streamed) browser session
    scoped to a single target URL, so the authorized human user can
    complete any CAPTCHA/challenge themselves. No automated solving occurs.
    """

    def __init__(
        self,
        target_url: str,
        investigation_id: str,
        challenge_id: str,
        timeout_seconds: int = 120,
    ) -> None:
        self.target_url = target_url
        self.investigation_id = investigation_id
        self.challenge_id = challenge_id
        self.timeout_seconds = timeout_seconds

        self.playwright: Playwright | None = None
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None

        self.resolved_cookies: list[dict[str, Any]] | None = None
        self.resolved_user_agent: str | None = None
        self.status: str = "awaiting_human_verification"
        self._poll_task: asyncio.Task[None] | None = None

    async def start(self) -> str:
        """Launches the Playwright Chromium browser session."""
        if not PLAYWRIGHT_AVAILABLE or async_playwright is None:
            raise RuntimeError("Playwright package is not installed on system")

        self.playwright = await async_playwright().start()

        # Attempt launching headful browser for local operator; fallback to headless for headless servers
        try:
            self.browser = await self.playwright.chromium.launch(
                headless=False,
                args=["--no-sandbox", "--disable-setuid-sandbox"],
            )
        except Exception:
            logger.info("Non-headless mode not supported on current system; falling back to streamable mode.")
            self.browser = await self.playwright.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-setuid-sandbox"],
            )

        self.context = await self.browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        )
        self.page = await self.context.new_page()
        try:
            await self.page.goto(self.target_url, wait_until="domcontentloaded", timeout=30000)
        except Exception as exc:
            logger.warning("Initial navigation to %s encountered error: %s", self.target_url, exc)

        return self.challenge_id

    async def wait_for_human_to_clear_challenge(self) -> dict[str, Any]:
        """
        Polls the page for challenge markers. Returns once the challenge
        page is no longer present (i.e., the human solved it) or timeout occurs.
        """
        elapsed = 0
        interval = 2
        while elapsed < self.timeout_seconds:
            if not self.page or self.page.is_closed():
                break

            try:
                content = await self.page.content()
                if not self._is_challenge_present(content):
                    self.resolved_cookies = await self.context.cookies() if self.context else []
                    self.resolved_user_agent = await self.page.evaluate("navigator.userAgent")
                    self.status = "resolved"

                    # Update challenge record in DB
                    db = await get_db()
                    now_str = datetime.datetime.now(datetime.UTC).isoformat()
                    await db.challenges.update_one(
                        {"_id": self.challenge_id},
                        {
                            "$set": {
                                "status": "resolved",
                                "resolved_cookies": self.resolved_cookies,
                                "resolved_user_agent": self.resolved_user_agent,
                                "resolved_at": now_str,
                            }
                        },
                    )

                    # Log security audit entry (NO SOLVED ANSWER CONTENT STORED)
                    audit_doc = {
                        "investigation_id": self.investigation_id,
                        "event_type": "human_verification_completed_by_operator",
                        "challenge_id": self.challenge_id,
                        "target_url": self.target_url,
                        "timestamp": now_str,
                    }
                    await db.audit_events.insert_one(audit_doc)

                    return {
                        "status": "resolved",
                        "cookies": self.resolved_cookies,
                        "user_agent": self.resolved_user_agent,
                    }
            except Exception as exc:
                logger.debug("Error during challenge presence check: %s", exc)

            await asyncio.sleep(interval)
            elapsed += interval

        self.status = "timeout"
        db = await get_db()
        await db.challenges.update_one(
            {"_id": self.challenge_id},
            {"$set": {"status": "blocked_by_challenge"}},
        )
        return {"status": "timeout"}

    def _is_challenge_present(self, html: str) -> bool:
        """Checks for common anti-bot / CAPTCHA challenge markers in page source."""
        markers = [
            "cf-turnstile",
            "g-recaptcha",
            "h-captcha",
            "Just a moment",
            "Checking your browser",
            "Please verify you are human",
            "challenges.cloudflare.com",
        ]
        return any(m in html for m in markers)

    async def capture_frame(self) -> bytes | None:
        """Captures a PNG screenshot of the browser page for UI streaming."""
        if not self.page or self.page.is_closed():
            return None
        try:
            return await self.page.screenshot(type="png", full_page=False)
        except Exception:
            return None

    async def dispatch_input(self, event: dict[str, Any]) -> None:
        """Forwards human operator mouse and keyboard inputs to the live browser page."""
        if not self.page or self.page.is_closed():
            return

        evt_type = event.get("type")
        x = event.get("x")
        y = event.get("y")
        button = event.get("button", "left")

        try:
            if evt_type == "click" and x is not None and y is not None:
                await self.page.mouse.click(x, y, button=button)
            elif evt_type == "move" and x is not None and y is not None:
                await self.page.mouse.move(x, y)
            elif evt_type == "type" and event.get("text"):
                await self.page.keyboard.type(event["text"])
            elif evt_type == "keydown" and event.get("key"):
                await self.page.keyboard.press(event["key"])
        except Exception as exc:
            logger.debug("Could not dispatch input event %s to browser: %s", evt_type, exc)

    async def close(self) -> None:
        """Closes all browser resources cleanly."""
        if self.context:
            try:
                await self.context.close()
            except Exception:
                pass
        if self.browser:
            try:
                await self.browser.close()
            except Exception:
                pass
        if self.playwright:
            try:
                await self.playwright.stop()
            except Exception:
                pass


async def get_active_session(challenge_id: str) -> HumanVerificationSession | None:
    """Returns the active session for a given challenge_id."""
    async with _session_lock:
        return _active_sessions.get(challenge_id)


async def create_human_verification_session(
    investigation_id: str,
    challenge_id: str,
    target_url: str,
    timeout_seconds: int = 120,
) -> HumanVerificationSession:
    """
    Enforces the single-active-session per investigation rule and initializes a new session.
    """
    async with _session_lock:
        # Check if an active session exists for this investigation
        existing_for_inv = [
            cid for cid, s in _active_sessions.items() if s.investigation_id == investigation_id
        ]
        for old_cid in existing_for_inv:
            old_sess = _active_sessions.pop(old_cid, None)
            if old_sess:
                await old_sess.close()

        session = HumanVerificationSession(
            target_url=target_url,
            investigation_id=investigation_id,
            challenge_id=challenge_id,
            timeout_seconds=timeout_seconds,
        )
        _active_sessions[challenge_id] = session
        await session.start()

        # Start background wait task
        session._poll_task = asyncio.create_task(session.wait_for_human_to_clear_challenge())
        return session


async def close_session(challenge_id: str) -> None:
    """Closes and removes an active session."""
    async with _session_lock:
        session = _active_sessions.pop(challenge_id, None)
        if session:
            await session.close()


async def resume_paused_request(challenge_id: str) -> dict[str, Any]:
    """
    Resumes a paused request using only the session cookies and user-agent
    obtained from the human operator's verified session.

    Cookies/tokens are discarded immediately after single use for that request.
    """
    db = await get_db()
    challenge = await db.challenges.find_one({"_id": challenge_id})
    if not challenge:
        return {"status": "not_found", "error": "Challenge record not found"}

    if challenge.get("status") != "resolved":
        return {"status": "not_ready", "error": "Challenge is not resolved"}

    resolved_cookies = challenge.get("resolved_cookies", [])
    resolved_user_agent = challenge.get("resolved_user_agent", "")
    target_url = challenge.get("target_url")

    if not target_url:
        return {"status": "error", "error": "No target URL recorded for challenge"}

    # Format cookies for httpx request
    cookie_dict = {}
    if isinstance(resolved_cookies, list):
        for c in resolved_cookies:
            if isinstance(c, dict) and "name" in c and "value" in c:
                cookie_dict[c["name"]] = c["value"]

    headers = {}
    if resolved_user_agent:
        headers["User-Agent"] = resolved_user_agent

    try:
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.get(target_url, cookies=cookie_dict, headers=headers)
            result = {
                "status": "resumed_success",
                "status_code": response.status_code,
                "content_length": len(response.content),
                "headers": dict(response.headers),
            }
    except Exception as exc:
        result = {"status": "resume_failed", "error": str(exc)}
    finally:
        # SINGLE-USE COOKIE DISPOSAL RULE:
        # Immediately purge resolved cookies and user-agent from database to prevent reuse
        await db.challenges.update_one(
            {"_id": challenge_id},
            {
                "$unset": {
                    "resolved_cookies": "",
                    "resolved_user_agent": "",
                },
                "$set": {
                    "cookies_purged_at": datetime.datetime.now(datetime.UTC).isoformat(),
                    "status": "completed",
                },
            },
        )

    return result

"""
OpenTrace Local — Osintgram Local Tool Adapter.

Integrates Datalux/Osintgram for public Instagram OSINT.

Default status: DISABLED / terms_restricted.
This tool will NOT run unless ALL of the following are true:
  1. OSINTGRAM_ENABLED=true in environment.
  2. OSINTGRAM_REPO_PATH points to a valid repository clone.
  3. OSINTGRAM_USERNAME and OSINTGRAM_PASSWORD are set (or OSINTGRAM_HIKERAPI_TOKEN).
  4. OSINTGRAM_ALLOW_AUTHORIZED_SESSION=true.

Even when enabled, the tool is marked `terms_restricted` because
Osintgram's compatibility with current Instagram API terms cannot be guaranteed.

Operator responsibilities:
  - Only use authorized account sessions.
  - Only query public profiles.
  - No private content, private messages, or unauthorized access.
  - Credentials managed via .env only — never committed to source control.

Credentials are NEVER stored in MongoDB, logged, displayed in UI, or hardcoded.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import shutil
import time

from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.local_tools.osintgram_policy import OsintgramPolicy
from app.normalization.normalizers import compute_sha256, normalize_username
from app.schemas.finding import EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)

# Safe Instagram username pattern: 1-30 chars, alphanumeric/underscore/period
_INSTAGRAM_USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_\.]{1,30}$")


def _sanitize_instagram_username(raw: str) -> str | None:
    """Normalizes and validates an Instagram username."""
    clean = normalize_username(raw)
    # Strip instagram.com URLs
    if "instagram.com" in clean:
        clean = clean.rstrip("/").split("/")[-1]
    if _INSTAGRAM_USERNAME_PATTERN.match(clean):
        return clean
    return None


class OsintgramAdapter(BaseLocalTool):
    """
    Public Instagram OSINT via Osintgram.
    Disabled by default — requires explicit operator configuration.
    """

    metadata = LocalToolMetadata(
        id="osintgram",
        name="Osintgram Public Instagram Profile OSINT",
        category="social_media",
        executable_name="osintgram",
        supported_indicators=["username", "url"],
        is_network_enabled=True,
        docs_url="https://github.com/Datalux/Osintgram",
        terms_url="https://github.com/Datalux/Osintgram/blob/master/LICENSE",
        free_tier_status="Open Source (GPL-3.0) — Requires Instagram account + manual config",
        privacy_notes=(
            "Queries public Instagram profile pages only. "
            "Requires operator Instagram account (not stored in DB). "
            "No private content, no private messages, no unauthorized account access."
        ),
        limitations=(
            "Osintgram may depend on internal Instagram API endpoints whose availability, "
            "authentication requirements, and terms-of-service compliance can change at any time. "
            "Default status is terms_restricted."
        ),
        enabled_by_default=False,
    )

    def __init__(self) -> None:
        self._policy = OsintgramPolicy()

    def is_installed(self) -> bool:
        return self._policy.is_repo_present and (
            self._policy.has_credentials or self._policy.has_hikerapi_token
        )

    def get_version(self) -> str:
        if not self._policy.is_repo_present:
            return "repository not cloned"
        return f"osintgram (repo: {self._policy._repo_path})"

    def get_status(self):  # type: ignore[override]
        return self._policy.get_status_code()

    def _blocked_finding(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
        status: str,
    ) -> NormalizedFinding:
        """Returns a policy-blocked finding with full warnings."""
        # Map extended status codes to allowed NormalizedFinding status literals
        _status_map = {
            "disabled": "disabled",
            "not_configured": "not_configured",
            "missing_credentials": "not_configured",   # closest allowed value
            "terms_restricted": "disabled",             # closest allowed value
        }
        allowed_status = _status_map.get(status, "error")
        return NormalizedFinding(
            investigation_id=investigation_id,
            indicator_id=indicator_id,
            provider="osintgram",
            category="social_media",
            input_type=indicator_type,
            input_hash=compute_sha256(indicator_value),
            status=allowed_status,
            observed_value=self._policy.get_blocking_reason(),
            data={"policy_status": status},
            confidence_label="unverified",
            confidence_reason="Tool blocked by policy.",
            warnings=self._policy.get_warnings(),
            identity_claim=False,
        )

    async def run(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        """
        Runs Osintgram for a single public Instagram username.
        Returns terms_restricted / disabled / missing_credentials if not configured.
        """
        status_code = self._policy.get_status_code()

        # Block immediately if not in a runnable state
        if status_code in ("disabled", "not_configured", "missing_credentials"):
            return [self._blocked_finding(
                investigation_id, indicator_id, indicator_type, indicator_value, status_code,
            )]

        # Sanitize Instagram username
        clean_username = _sanitize_instagram_username(indicator_value)
        if not clean_username:
            return [NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="osintgram",
                category="social_media",
                input_type=indicator_type,
                input_hash=compute_sha256(indicator_value),
                status="error",
                observed_value="Invalid Instagram username format.",
                confidence_label="unverified",
                confidence_reason="Input failed Instagram username validation.",
                warnings=["Instagram usernames must be 1-30 chars: letters, numbers, underscore, period."],
                identity_claim=False,
            )]

        # Build fixed safe command — no user-controlled arguments
        python_exe = shutil.which("python3") or "python3"
        repo_path = self._policy._repo_path
        main_script = os.path.join(repo_path, "main.py")  # type: ignore[arg-type]

        cmd = [python_exe, main_script, clean_username]

        # Credentials are passed via env (never via CLI args — they would appear in ps output)
        from app.config import settings
        env = {
            **os.environ,
            # Do NOT log these; they appear only in subprocess environment
            **({"IG_USERNAME": settings.OSINTGRAM_USERNAME} if settings.OSINTGRAM_USERNAME else {}),
            **({"IG_PASSWORD": settings.OSINTGRAM_PASSWORD} if settings.OSINTGRAM_PASSWORD else {}),
            **({"HIKERAPI_TOKEN": settings.OSINTGRAM_HIKERAPI_TOKEN} if settings.OSINTGRAM_HIKERAPI_TOKEN else {}),
        }
        # Scrub credential keys from log entries
        safe_env_keys = [k for k in env if k not in ("IG_USERNAME", "IG_PASSWORD", "HIKERAPI_TOKEN")]
        logger.debug("[Osintgram] Environment keys passed (credentials excluded from log): %s", safe_env_keys[:5])

        timeout_secs = 60
        input_hash = compute_sha256(clean_username)
        logger.info("[Osintgram] Scanning public Instagram (hash=%s)", input_hash[:8])
        start = time.monotonic()

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=repo_path,
                env=env,
                stdin=asyncio.subprocess.DEVNULL,  # No interactive input
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    proc.communicate(), timeout=float(timeout_secs),
                )
            except TimeoutError:
                try:
                    proc.kill()
                    await proc.wait()
                except ProcessLookupError:
                    pass
                return [NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="osintgram",
                    category="social_media",
                    input_type=indicator_type,
                    input_hash=input_hash,
                    status="error",
                    observed_value=f"Osintgram timed out after {timeout_secs}s.",
                    confidence_label="unverified",
                    confidence_reason="Execution timeout.",
                    warnings=self._policy.get_warnings(),
                    identity_claim=False,
                )]

            duration = round(time.monotonic() - start, 2)
            stdout = stdout_bytes.decode("utf-8", errors="replace")
            stderr = stderr_bytes.decode("utf-8", errors="replace")
            combined = stdout + stderr
            combined_lower = combined.lower()

            # CAPTCHA / 2FA / login challenge detection
            challenge_signals = [
                "captcha", "two-factor", "2fa", "challenge required",
                "login required", "checkpoint", "suspicious activity",
                "429", "rate limit", "403",
            ]
            if any(sig in combined_lower for sig in challenge_signals):
                return [NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="osintgram",
                    category="social_media",
                    input_type=indicator_type,
                    input_hash=input_hash,
                    status="disabled",
                    observed_value="Osintgram paused: CAPTCHA, 2FA, or login challenge detected.",
                    data={"duration_seconds": duration},
                    confidence_label="unverified",
                    confidence_reason="Platform challenge requires manual operator intervention.",
                    warnings=[
                        "CAPTCHA/2FA detected. No automated bypass performed.",
                        "Only this source is paused — other tools continue.",
                        *self._policy.get_warnings(),
                    ],
                    identity_claim=False,
                )]

            # Parse output
            findings = self._parse_output(
                combined, investigation_id, indicator_id, indicator_type,
                input_hash, clean_username, duration,
            )
            return findings

        except Exception as exc:
            # Scrub any credential-related text from error messages
            safe_msg = str(exc).replace(
                str(os.environ.get("OSINTGRAM_PASSWORD", "")), "[REDACTED]"
            )
            logger.exception("[Osintgram] Execution error (credentials redacted): %s", safe_msg)
            return [NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="osintgram",
                category="social_media",
                input_type=indicator_type,
                input_hash=input_hash,
                status="error",
                observed_value=f"Osintgram error for @{clean_username}: {safe_msg}",
                confidence_label="unverified",
                confidence_reason="Execution failed.",
                warnings=self._policy.get_warnings(),
                identity_claim=False,
            )]

    def _parse_output(
        self,
        output: str,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        input_hash: str,
        username: str,
        duration: float,
    ) -> list[NormalizedFinding]:
        """Parses Osintgram text output into normalized findings."""
        findings: list[NormalizedFinding] = []
        url_pattern = re.compile(r"https?://[^\s<>\"']+")
        profile_url = f"https://www.instagram.com/{username}/"

        # Extract URLs from output
        urls = list(set(url_pattern.findall(output)))[:10]

        # Look for profile metadata lines
        follower_match = re.search(r"followers[:\s]+(\d+)", output, re.IGNORECASE)
        following_match = re.search(r"following[:\s]+(\d+)", output, re.IGNORECASE)
        posts_match = re.search(r"posts[:\s]+(\d+)", output, re.IGNORECASE)
        bio_match = re.search(r"bio[:\s]+(.+?)(?:\n|$)", output, re.IGNORECASE)

        public_metadata: dict = {}
        summary_parts = []

        if follower_match:
            public_metadata["public_followers_count"] = follower_match.group(1)
            summary_parts.append(f"Followers: {follower_match.group(1)}")
        if following_match:
            public_metadata["public_following_count"] = following_match.group(1)
        if posts_match:
            public_metadata["public_posts_count"] = posts_match.group(1)
        if bio_match:
            public_metadata["public_bio"] = bio_match.group(1).strip()[:200]

        if public_metadata or urls:
            summary = ", ".join(summary_parts) if summary_parts else "Public profile data retrieved."
            findings.append(NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="osintgram",
                category="social_media",
                input_type=indicator_type,
                input_hash=input_hash,
                status="success",
                source_url=profile_url,
                observed_value=f"Public Instagram profile @{username}: {summary}",
                data={
                    "username": username,
                    "profile_url": profile_url,
                    "public_metadata": public_metadata,
                    "duration_seconds": duration,
                },
                evidence=[EvidenceItem(
                    type="url",
                    value=profile_url,
                    source="osintgram",
                )],
                confidence_label="observed",
                confidence_reason="Public profile page metadata retrieved from public Instagram page.",
                warnings=[
                    "A public Instagram account observation does NOT identify a real-world person.",
                    "Follower/following counts are public-page data only.",
                    *self._policy.get_warnings(),
                ],
                identity_claim=False,
            ))
        else:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="osintgram",
                category="social_media",
                input_type=indicator_type,
                input_hash=input_hash,
                status="empty",
                observed_value=f"No public data found for Instagram @{username}.",
                data={"username": username, "duration_seconds": duration},
                confidence_label="unverified",
                confidence_reason="No public data extracted from Osintgram output.",
                warnings=self._policy.get_warnings(),
                identity_claim=False,
            ))

        return findings

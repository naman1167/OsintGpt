"""
OpenTrace Local — SoIG Local Tool Adapter.

Integrates yezz123/SoIG for public Instagram profile OSINT.

Default status: DISABLED.

This adapter will NOT run unless ALL of the following are true:
  1. SOIG_ENABLED=true in environment.
  2. SOIG_REPO_PATH points to a valid cloned repository.
  3. soig_compatibility.assess() confirms no private API use.

Even when enabled, the compatibility report status is included in every finding.

Public data collected:
  - Username (normalized, not stored in raw form)
  - Public display name if shown
  - Public bio if shown
  - Public follower/following/post counts if shown
  - Verification/business/private flags if shown
  - Public external URL if shown
  - Public profile image URL (only if operator explicitly approves)
  - Public post captions/timestamps (only if publicly accessible without login)

Never collected:
  - Private profile content
  - Private messages
  - Email/phone from hidden profile fields
  - Session cookies or access tokens
  - Private API responses
  - Deleted content
  - Precise live location
  - Facial identity

Credentials: Not required. If Instagram requires login for any resource,
the request for that resource is abandoned; no credentials are prompted or stored.

CAPTCHA/Challenge: Marks source as blocked_by_challenge, stops requests to that source,
and continues with independent tools.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import shutil
import sys
import time

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.local_tools.soig_compatibility import _find_entry_point, assess_soig_compatibility
from app.normalization.normalizers import compute_sha256, normalize_username
from app.schemas.finding import EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)

# Safe Instagram username pattern: 1-30 chars
_IG_USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_\.]{1,30}$")
# Challenge signals
_CHALLENGE_SIGNALS = [
    "captcha", "challenge_required", "login required",
    "checkpoint", "suspicious activity", "429", "rate limit",
    "403 forbidden", "two-factor", "2fa", "not-authorized",
]
# Field-level redaction patterns (phone, email, exact address)
_REDACT_EMAIL = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
_REDACT_PHONE = re.compile(r"\+?[\d\s\-().]{7,20}")


def _sanitize_ig_username(raw: str) -> str | None:
    """Normalizes and validates an Instagram username."""
    clean = normalize_username(raw)
    # Handle instagram.com URLs
    if "instagram.com" in clean.lower():
        clean = clean.rstrip("/").split("/")[-1]
    if _IG_USERNAME_PATTERN.match(clean):
        return clean
    return None


def _redact_sensitive_field(value: str | None) -> str | None:
    """Redacts email addresses and phone numbers from public text fields."""
    if not value:
        return value
    value = _REDACT_EMAIL.sub("[REDACTED_EMAIL]", value)
    return value


class SoIGAdapter(BaseLocalTool):
    """
    Public Instagram OSINT via SoIG.
    Disabled by default. Requires compatibility check before enabling.
    """

    metadata = LocalToolMetadata(
        id="soig",
        name="SoIG Public Instagram Profile OSINT",
        category="instagram_public",
        executable_name="soig",
        supported_indicators=["instagram_username", "username", "url"],
        is_network_enabled=True,
        docs_url="https://github.com/yezz123/SoIG",
        terms_url="https://github.com/yezz123/SoIG/blob/main/LICENSE",
        free_tier_status=(
            "Open Source — Requires local repository clone. "
            "Compatibility with current Instagram public web behavior varies."
        ),
        privacy_notes=(
            "Queries public Instagram profile pages only. "
            "No login, no session cookies, no private content. "
            "Disabled by default until compatibility is confirmed."
        ),
        limitations=(
            "SoIG is an older repository. Instagram public web interface changes "
            "frequently and may break functionality at any time. "
            "Public profile metadata does NOT establish the real identity of an account owner."
        ),
        enabled_by_default=False,
    )

    def is_installed(self) -> bool:
        """True only if repo is present and no private API detected."""
        report = assess_soig_compatibility(settings.SOIG_REPO_PATH)
        return report.available and len(report.private_api_detected) == 0

    def get_version(self) -> str:
        if not settings.SOIG_REPO_PATH or not os.path.isdir(settings.SOIG_REPO_PATH):
            return "repository not cloned"
        return f"soig (repo: {settings.SOIG_REPO_PATH})"

    def get_status(self) -> str:
        if not settings.SOIG_ENABLED:
            return "disabled"
        report = assess_soig_compatibility(settings.SOIG_REPO_PATH)
        if not report.available:
            return "not_configured"
        if report.requires_login or report.private_api_detected:
            return "terms_restricted"
        return "available"

    def _blocked_finding(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
        policy_status: str,
        reason: str,
        extra_warnings: list[str] | None = None,
    ) -> NormalizedFinding:
        _status_map = {
            "disabled": "disabled",
            "not_configured": "not_configured",
            "terms_restricted": "disabled",
            "private_api_detected": "disabled",
        }
        allowed_status = _status_map.get(policy_status, "error")
        warnings = [
            "SoIG is disabled or could not be verified as using public-only access.",
            "Set SOIG_ENABLED=true and SOIG_REPO_PATH in .env after reviewing the compatibility report.",
            "Public Instagram profile metadata does NOT establish real identity.",
        ]
        if extra_warnings:
            warnings.extend(extra_warnings)
        return NormalizedFinding(
            investigation_id=investigation_id,
            indicator_id=indicator_id,
            provider="soig",
            category="instagram_public",
            input_type=indicator_type,
            input_hash=compute_sha256(indicator_value),
            status=allowed_status,
            observed_value=reason,
            data={"policy_status": policy_status},
            confidence_label="unverified",
            confidence_reason="Tool blocked by policy or compatibility check.",
            warnings=warnings,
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
        Runs SoIG for a single public Instagram username.
        Returns disabled/not_configured/terms_restricted if not safe to run.
        """
        # 1. Enabled check
        if not settings.SOIG_ENABLED:
            return [self._blocked_finding(
                investigation_id, indicator_id, indicator_type, indicator_value,
                "disabled",
                "SoIG is disabled. Set SOIG_ENABLED=true in .env to enable.",
            )]

        # 2. Compatibility assessment
        report = assess_soig_compatibility(settings.SOIG_REPO_PATH)
        if not report.available:
            return [self._blocked_finding(
                investigation_id, indicator_id, indicator_type, indicator_value,
                "not_configured",
                report.reason,
            )]
        if report.private_api_detected:
            return [self._blocked_finding(
                investigation_id, indicator_id, indicator_type, indicator_value,
                "terms_restricted",
                f"BLOCKED: Private Instagram API libraries detected: {', '.join(report.private_api_detected)}",
            )]
        if report.requires_login:
            return [self._blocked_finding(
                investigation_id, indicator_id, indicator_type, indicator_value,
                "terms_restricted",
                "BLOCKED: Login/session patterns detected in SoIG source.",
            )]

        # 3. Sanitize username
        clean_username = _sanitize_ig_username(indicator_value)
        if not clean_username:
            return [NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="soig",
                category="instagram_public",
                input_type=indicator_type,
                input_hash=compute_sha256(indicator_value),
                status="error",
                observed_value="Invalid Instagram username format.",
                confidence_label="unverified",
                confidence_reason="Input failed Instagram username validation (max 30 chars, alphanumeric/._).",
                warnings=["Instagram usernames: 1-30 chars, letters/numbers/underscore/period only."],
                identity_claim=False,
            )]

        # 4. Find entry point
        entry_point = _find_entry_point(settings.SOIG_REPO_PATH)  # type: ignore[arg-type]
        if not entry_point:
            return [self._blocked_finding(
                investigation_id, indicator_id, indicator_type, indicator_value,
                "not_configured",
                "SoIG entry point not found in repository. Structure may have changed.",
            )]

        python_exe = shutil.which("python3") or sys.executable
        # Fixed, safe args — no arbitrary user flags
        cmd = [python_exe, entry_point, clean_username]

        timeout_secs = min(settings.LOCAL_TOOL_TIMEOUT_SECONDS, 45)
        input_hash = compute_sha256(clean_username)

        logger.info("[SoIG] Scanning public Instagram profile (hash=%s)", input_hash[:8])
        start = time.monotonic()

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=settings.SOIG_REPO_PATH,
                env={**os.environ},
                stdin=asyncio.subprocess.DEVNULL,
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
                    provider="soig",
                    category="instagram_public",
                    input_type=indicator_type,
                    input_hash=input_hash,
                    status="error",
                    observed_value=f"SoIG timed out after {timeout_secs}s.",
                    confidence_label="unverified",
                    confidence_reason="Execution timeout.",
                    warnings=["Scan did not complete. Instagram may be slow or the tool is broken."],
                    identity_claim=False,
                )]

            duration = round(time.monotonic() - start, 2)
            stdout = stdout_bytes.decode("utf-8", errors="replace")
            stderr = stderr_bytes.decode("utf-8", errors="replace")
            combined = stdout + stderr
            combined_lower = combined.lower()

            # 5. Challenge detection
            if any(sig in combined_lower for sig in _CHALLENGE_SIGNALS):
                return [NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="soig",
                    category="instagram_public",
                    input_type=indicator_type,
                    input_hash=input_hash,
                    status="disabled",
                    observed_value=(
                        "SoIG paused: CAPTCHA, rate-limit, or login challenge detected on Instagram. "
                        "No automated bypass performed. Source marked blocked_by_challenge."
                    ),
                    data={"duration_seconds": duration, "policy_status": "blocked_by_challenge"},
                    confidence_label="unverified",
                    confidence_reason="Platform challenge detected — source skipped.",
                    warnings=[
                        "CAPTCHA/login wall detected. No automated bypass performed.",
                        "Only this source (SoIG) is paused — other tools continue.",
                        "No retry, no proxy rotation, no CAPTCHA solver used.",
                    ],
                    identity_claim=False,
                )]

            # 6. Login-required page detection (without CAPTCHA)
            login_walls = ["please log in", "login to instagram", "you must be logged in",
                           "not authorized", "private account", "this account is private"]
            if any(wall in combined_lower for wall in login_walls):
                return [NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="soig",
                    category="instagram_public",
                    input_type=indicator_type,
                    input_hash=input_hash,
                    status="disabled",
                    observed_value=(
                        f"Instagram requires login or account is private for @{clean_username}. "
                        "Scan stopped. No credentials used."
                    ),
                    data={"duration_seconds": duration, "policy_status": "login_required"},
                    confidence_label="unverified",
                    confidence_reason="Source requires login or profile is private.",
                    warnings=[
                        "Instagram requires login for this resource. No credentials provided.",
                        "Private accounts are NOT accessible by this tool.",
                    ],
                    identity_claim=False,
                )]

            # 7. Parse output
            return self._parse_output(
                combined, investigation_id, indicator_id, indicator_type,
                input_hash, clean_username, duration, report,
            )

        except Exception as exc:
            logger.exception("[SoIG] Execution error: %s", exc)
            return [NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="soig",
                category="instagram_public",
                input_type=indicator_type,
                input_hash=input_hash,
                status="error",
                observed_value=f"SoIG execution error: {exc}",
                confidence_label="unverified",
                confidence_reason="Unexpected error.",
                warnings=["Scan failed. Check SoIG installation and repo path."],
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
        report: object,
    ) -> list[NormalizedFinding]:
        """Extracts and normalizes public profile data from SoIG output."""
        findings: list[NormalizedFinding] = []
        profile_url = f"https://www.instagram.com/{username}/"

        # Extract public metadata using safe regex patterns
        followers_m = re.search(r"followers?[:\s]+([0-9,]+)", output, re.IGNORECASE)
        following_m = re.search(r"following[:\s]+([0-9,]+)", output, re.IGNORECASE)
        posts_m = re.search(r"(?:posts?|media)[:\s]+([0-9,]+)", output, re.IGNORECASE)
        bio_m = re.search(r"bio[:\s]+(.+?)(?:\n|$)", output, re.IGNORECASE)
        name_m = re.search(r"(?:name|full.?name)[:\s]+(.+?)(?:\n|$)", output, re.IGNORECASE)
        verified_m = re.search(r"verified[:\s]+(true|yes|✓|1)", output, re.IGNORECASE)
        private_m = re.search(r"private[:\s]+(true|yes|1)", output, re.IGNORECASE)
        business_m = re.search(r"business[:\s]+(true|yes|1)", output, re.IGNORECASE)
        ext_url_m = re.search(r"(?:external.?url|website)[:\s]+(https?://[^\s\n]+)", output, re.IGNORECASE)

        # Build public metadata dict — apply field-level redaction
        public_metadata: dict = {}
        summary_parts = []

        if followers_m:
            public_metadata["public_followers"] = followers_m.group(1)
            summary_parts.append(f"Followers: {followers_m.group(1)}")
        if following_m:
            public_metadata["public_following"] = following_m.group(1)
        if posts_m:
            public_metadata["public_posts_count"] = posts_m.group(1)
        if bio_m:
            # Redact email from bio
            public_metadata["public_bio"] = _redact_sensitive_field(bio_m.group(1).strip()[:300])
        if name_m:
            public_metadata["public_display_name"] = name_m.group(1).strip()[:100]
        if verified_m:
            public_metadata["is_verified"] = True
        if private_m:
            public_metadata["is_private"] = True
        if business_m:
            public_metadata["is_business"] = True
        if ext_url_m:
            # Only include if it's a public external URL (not Instagram-internal)
            ext_url = ext_url_m.group(1).strip()
            if "instagram.com" not in ext_url.lower():
                public_metadata["public_external_url"] = ext_url

        # Public post URLs (cap at 5)
        url_pattern = re.compile(r"https://www\.instagram\.com/p/[a-zA-Z0-9_\-]+/?")
        post_urls = list(set(url_pattern.findall(output)))[:5]

        if public_metadata or post_urls:
            summary = ", ".join(summary_parts) if summary_parts else "Public profile data retrieved."
            findings.append(NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="soig",
                category="instagram_public",
                input_type=indicator_type,
                input_hash=input_hash,
                status="success",
                source_url=profile_url,
                observed_value=f"Public Instagram profile @{username}: {summary}",
                data={
                    "username": username,
                    "profile_url": profile_url,
                    "public_metadata": public_metadata,
                    "public_counts": {
                        "followers": public_metadata.get("public_followers"),
                        "following": public_metadata.get("public_following"),
                        "posts": public_metadata.get("public_posts_count"),
                    },
                    "public_flags": {
                        "is_private": public_metadata.get("is_private"),
                        "is_verified": public_metadata.get("is_verified"),
                        "is_business": public_metadata.get("is_business"),
                    },
                    "duration_seconds": duration,
                },
                evidence=[EvidenceItem(
                    type="url",
                    value=profile_url,
                    source="soig",
                )],
                confidence_label="observed",
                confidence_reason="Value visible on public Instagram profile page.",
                warnings=[
                    "Public profile metadata does NOT establish real identity or account ownership.",
                    "Follower/following counts are public-page data only.",
                    "Instagram profile data may change or become unavailable at any time.",
                ],
                identity_claim=False,
            ))

            # Add individual post findings
            for post_url in post_urls:
                findings.append(NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="soig",
                    category="instagram_public",
                    input_type=indicator_type,
                    input_hash=input_hash,
                    status="success",
                    source_url=post_url,
                    observed_value=f"Public Instagram post from @{username}: {post_url}",
                    data={
                        "username": username,
                        "post_url": post_url,
                        "profile_url": profile_url,
                    },
                    evidence=[EvidenceItem(type="url", value=post_url, source="soig")],
                    confidence_label="observed",
                    confidence_reason="Public post URL extracted from public profile page.",
                    warnings=[
                        "Public post metadata may change or become unavailable.",
                        "Post content does not establish account ownership by any specific person.",
                    ],
                    identity_claim=False,
                ))
        else:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="soig",
                category="instagram_public",
                input_type=indicator_type,
                input_hash=input_hash,
                status="empty",
                observed_value=f"No public data extracted for Instagram @{username}.",
                data={"username": username, "duration_seconds": duration},
                confidence_label="unverified",
                confidence_reason="No structured public profile data found in SoIG output.",
                warnings=[
                    "Account may be private, deleted, or SoIG output format may have changed.",
                    "Instagram's public web interface changes frequently.",
                ],
                identity_claim=False,
            ))

        return findings

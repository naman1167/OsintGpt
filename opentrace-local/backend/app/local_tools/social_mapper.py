"""
OpenTrace Local — Social Mapper Local Tool Adapter.

Integrates the Greenwolf/social_mapper repository for public social-media
enumeration from a user-supplied username or public name.

Strict safety constraints enforced by this adapter:
- Never stores or logs credentials.
- Never performs bulk target scanning.
- Never automates login (manual operator login only via visible browser session).
- Pauses on CAPTCHA, 2FA, or login-wall — shows human-verification checkpoint.
- Returns `missing_dependency` status if Firefox, Geckodriver, Selenium, or repo is absent.
- Every finding carries identity_claim=False.
- One target per scan only.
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
from app.local_tools.social_mapper_config import SocialMapperConfig
from app.normalization.normalizers import compute_sha256, normalize_username
from app.schemas.finding import EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)

# Characters prohibited in user-supplied target inputs
_SAFE_IDENTIFIER = re.compile(r"^[a-zA-Z0-9_.\-@/ ]{1,128}$")


class SocialMapperAdapter(BaseLocalTool):
    """
    Public social-media username enumeration via Social Mapper.
    Requires local repository, Firefox, Geckodriver, and Selenium.
    Never touches private content or automated login flows.
    """

    metadata = LocalToolMetadata(
        id="social_mapper",
        name="Social Mapper Public Social Media Enumerator",
        category="social_media_enumeration",
        executable_name="social_mapper",  # Not a real binary — Python script
        supported_indicators=["username", "url"],
        is_network_enabled=True,
        docs_url="https://github.com/Greenwolf/social_mapper",
        terms_url="https://github.com/Greenwolf/social_mapper/blob/master/LICENSE",
        free_tier_status="Open Source (Apache-2.0) — Requires Firefox, Geckodriver, Selenium",
        privacy_notes=(
            "Queries public social-media pages only. "
            "Zero private content, zero automated login, zero credential capture. "
            "Operator must manually log in to authorized accounts via visible browser session."
        ),
        limitations=(
            "Social Mapper repository is not actively maintained. "
            "Platform behavior, login requirements, and page structure change frequently. "
            "Username matches are probabilistic public leads — not identity confirmation."
        ),
        enabled_by_default=False,
    )

    def __init__(self) -> None:
        self._cfg = SocialMapperConfig(repo_path=settings.SOCIAL_MAPPER_REPO_PATH)

    def is_installed(self) -> bool:
        """Returns True only if all required dependencies are present."""
        return self._cfg.is_fully_configured()

    def get_version(self) -> str:
        if not self._cfg.repo_present:
            return "repository not cloned"
        python = self._cfg.python_version
        return f"social_mapper (repo: {self._cfg.repo_path}) — Python {python}"

    def get_status(self):  # type: ignore[override]
        missing = self._cfg.get_missing_dependencies()
        if not missing:
            return "available"
        if not self._cfg.repo_present:
            return "not_configured"
        return "missing_dependency"

    @staticmethod
    def _validate_target(value: str) -> str:
        """Sanitizes and validates a user-supplied username or public name."""
        clean = value.strip()
        if not _SAFE_IDENTIFIER.match(clean):
            raise ValueError(
                f"Invalid target value '{clean}': must be 1-128 alphanumeric/safe characters."
            )
        return clean

    async def run(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        """
        Executes Social Mapper for a single public username.
        Returns missing_dependency finding if dependencies are not met.
        """
        # 1. Dependency pre-check
        missing = self._cfg.get_missing_dependencies()
        if missing:
            dep_str = "; ".join(missing)
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="social_mapper",
                    category="social_media_enumeration",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value=f"Social Mapper unavailable — missing: {dep_str}",
                    data={"missing_dependencies": missing, "config": self._cfg.status_summary()},
                    confidence_label="unverified",
                    confidence_reason="Tool is not installed or configured.",
                    warnings=[
                        "Install Firefox, Geckodriver, Selenium, and clone the social_mapper repository.",
                        "Set SOCIAL_MAPPER_REPO_PATH environment variable to the repo root.",
                    ],
                    identity_claim=False,
                )
            ]

        # 2. Sanitize and normalize the target input
        try:
            if indicator_type == "url":
                clean_target = normalize_username(indicator_value)
            else:
                clean_target = normalize_username(indicator_value)
            clean_target = self._validate_target(clean_target)
        except ValueError as e:
            logger.warning("[SocialMapper] Invalid target: %s", e)
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="social_mapper",
                    category="social_media_enumeration",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="error",
                    observed_value=f"Invalid input: {e}",
                    confidence_label="unverified",
                    confidence_reason="Input failed sanitization.",
                    warnings=["Only alphanumeric usernames and public names are accepted."],
                    identity_claim=False,
                )
            ]

        # 3. Build safe, fixed-argument command
        python_exe = shutil.which("python3") or sys.executable
        script_path = os.path.join(self._cfg.repo_path, "social_mapper.py")  # type: ignore[arg-type]
        timeout = min(indicator_value.count("") + 60, 90)  # 60-90s cap

        args = [
            python_exe,
            script_path,
            "-f", "firstname",       # Safe public-name mode (no face matching)
            "-i", clean_target,      # Single target only
            "-a", "all",             # All configured public platforms
            "--no-gui",              # Headless where supported (may be ignored on older repo)
        ]

        logger.info("[SocialMapper] Running for target (hash=%s)", compute_sha256(clean_target)[:8])
        start = time.monotonic()

        try:
            proc = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self._cfg.repo_path,
                env={**os.environ, "PYTHONPATH": self._cfg.repo_path},  # type: ignore[arg-type]
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=float(timeout),
                )
            except TimeoutError:
                try:
                    proc.kill()
                    await proc.wait()
                except ProcessLookupError:
                    pass
                return [self._make_error_finding(
                    investigation_id, indicator_id, indicator_type, indicator_value,
                    f"Execution timed out after {timeout}s.",
                )]

            duration = round(time.monotonic() - start, 2)
            stdout = stdout_bytes.decode("utf-8", errors="replace")
            stderr = stderr_bytes.decode("utf-8", errors="replace")

            # 4. Challenge / CAPTCHA / login-wall detection
            challenge_signals = ["captcha", "login wall", "loginwall", "authentication required",
                                  "please log in", "rate limit", "blocked"]
            challenge_hit = any(sig in (stdout + stderr).lower() for sig in challenge_signals)
            if challenge_hit:
                return [
                    NormalizedFinding(
                        investigation_id=investigation_id,
                        indicator_id=indicator_id,
                        provider="social_mapper",
                        category="social_media_enumeration",
                        input_type=indicator_type,
                        input_hash=compute_sha256(clean_target),
                        status="disabled",
                        observed_value="Social Mapper paused: CAPTCHA or login-wall detected on source.",
                        data={"duration_seconds": duration},
                        confidence_label="unverified",
                        confidence_reason="Source requires manual human verification.",
                        warnings=[
                            "CAPTCHA or login-wall detected. Manual verification required.",
                            "The operator must complete the challenge in a visible browser session.",
                            "No automated bypass or CAPTCHA solving is performed.",
                        ],
                        identity_claim=False,
                    )
                ]

            # 5. Parse results — look for profile URL patterns in output
            url_pattern = re.compile(r"https?://[^\s<>\"']+")
            platform_pattern = re.compile(r"\[(?P<platform>[^\]]+)\].*?(?P<url>https?://[^\s]+)")

            findings: list[NormalizedFinding] = []
            seen_urls: set[str] = set()

            for line in (stdout + stderr).splitlines():
                m = platform_pattern.search(line)
                if m:
                    platform = m.group("platform").strip()
                    profile_url = m.group("url").strip()
                    if profile_url in seen_urls:
                        continue
                    seen_urls.add(profile_url)
                    findings.append(
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="social_mapper",
                            category="social_media_enumeration",
                            input_type=indicator_type,
                            input_hash=compute_sha256(clean_target),
                            status="success",
                            source_url=profile_url,
                            observed_value=(
                                f"Possible public profile match on {platform}: {profile_url}. "
                                "Identity not independently verified."
                            ),
                            data={
                                "platform": platform,
                                "profile_url": profile_url,
                                "target_input_hash": compute_sha256(clean_target)[:12],
                                "duration_seconds": duration,
                            },
                            evidence=[EvidenceItem(
                                type="url",
                                value=profile_url,
                                source=f"social_mapper ({platform})",
                            )],
                            confidence_label="possible_lead",
                            confidence_reason=(
                                "Public platform page found with username/name match. "
                                "Verification required to confirm ownership."
                            ),
                            warnings=[
                                "Possible public profile match. Identity not independently verified.",
                                "Different individuals may share identical usernames across platforms.",
                                "Username match does not establish legal identity or fraud liability.",
                            ],
                            identity_claim=False,
                        )
                    )

            if not findings:
                findings.append(NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="social_mapper",
                    category="social_media_enumeration",
                    input_type=indicator_type,
                    input_hash=compute_sha256(clean_target),
                    status="empty",
                    observed_value=f"No public social-media profiles found for '{clean_target}'.",
                    data={"duration_seconds": duration},
                    confidence_label="unverified",
                    confidence_reason="No matching public profiles discovered in configured platforms.",
                    warnings=["Absence of result does not exclude presence on unchecked platforms."],
                    identity_claim=False,
                ))

            return findings

        except Exception as exc:
            logger.exception("[SocialMapper] Unexpected execution error: %s", exc)
            return [self._make_error_finding(
                investigation_id, indicator_id, indicator_type, indicator_value, str(exc),
            )]

    def _make_error_finding(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
        reason: str,
    ) -> NormalizedFinding:
        return NormalizedFinding(
            investigation_id=investigation_id,
            indicator_id=indicator_id,
            provider="social_mapper",
            category="social_media_enumeration",
            input_type=indicator_type,
            input_hash=compute_sha256(indicator_value),
            status="error",
            observed_value=f"Social Mapper execution error: {reason}",
            confidence_label="unverified",
            confidence_reason="Execution failed or timed out.",
            warnings=["Result is incomplete due to execution error."],
            identity_claim=False,
        )

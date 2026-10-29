"""
OpenTrace Local — Sherlock Local Tool Adapter (Enhanced).

Executes exact public username lookups across public social network platforms.
Strict constraints:
- One username per scan, zero wordlists, zero bulk mode.
- Fixed 30s timeout, 1MB stdout cap.
- Structured JSON output where sherlock version supports it; falls back to stdout parsing.
- Every finding labeled as a public lead, never identity proof (identity_claim=False).
- Result cap: 25 URLs maximum.
- No arbitrary user-provided flags.
- No proxy rotation, no CAPTCHA bypass.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import tempfile

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.normalization.normalizers import compute_sha256, normalize_username
from app.schemas.finding import EvidenceItem, NormalizedFinding
from app.security.subprocess_runner import run_safe_subprocess

logger = logging.getLogger(__name__)

# Sherlock JSON output is available in versions that support --json flag
# Minimum version with JSON support (approximate)
_MIN_JSON_VERSION = (0, 14, 0)

# Rate limit / CAPTCHA signals in sherlock output
_CHALLENGE_SIGNALS = ["rate limit", "captcha", "403", "429", "too many requests", "blocked"]


def _parse_sherlock_version(version_str: str) -> tuple[int, ...]:
    """Parses sherlock version string into a sortable tuple."""
    nums = re.findall(r"\d+", version_str)
    try:
        return tuple(int(n) for n in nums[:3])
    except (ValueError, TypeError):
        return (0, 0, 0)


def _supports_json_output(version_str: str) -> bool:
    """Returns True if this sherlock version supports --json output."""
    parsed = _parse_sherlock_version(version_str)
    return parsed >= _MIN_JSON_VERSION


class SherlockAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="sherlock",
        name="Sherlock Public Social Network Profile Finder",
        category="username",
        executable_name="sherlock",
        supported_indicators=["username", "instagram_username"],
        is_network_enabled=True,
        docs_url="https://github.com/sherlock-project/sherlock",
        terms_url="https://github.com/sherlock-project/sherlock/blob/master/LICENSE",
        free_tier_status="Open Source (MIT) — install: pipx install sherlock-project",
        privacy_notes=(
            "Queries public HTTP status codes across social platform URLs. "
            "Zero login or private data access. One username per scan."
        ),
        limitations=(
            "Finding an exact username match does NOT prove the account belongs to the target "
            "person or entity. Username reuse across platforms is common."
        ),
        enabled_by_default=True,
    )

    def is_installed(self) -> bool:
        return shutil.which(self.metadata.executable_name) is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                [self.metadata.executable_name, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            return res.stdout.strip() or res.stderr.strip() or "sherlock-project"
        except Exception:
            return "unknown"

    def get_status(self) -> str:
        if self.is_installed():
            return "available"
        return "not_configured"

    async def run(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        """Runs sherlock for an exact single username. Uses JSON output if supported."""
        clean_user = normalize_username(indicator_value)
        # Strip instagram.com prefix if someone passed a profile URL
        if "instagram.com" in clean_user.lower():
            clean_user = clean_user.rstrip("/").split("/")[-1]
        if not clean_user:
            return []

        version_str = self.get_version()
        use_json = _supports_json_output(version_str)

        if use_json:
            return await self._run_json_mode(
                investigation_id, indicator_id, indicator_type, clean_user
            )
        else:
            return await self._run_stdout_mode(
                investigation_id, indicator_id, indicator_type, clean_user
            )

    async def _run_json_mode(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        clean_user: str,
    ) -> list[NormalizedFinding]:
        """Runs sherlock with --json output to a temp file for structured parsing."""
        tmp_dir = tempfile.mkdtemp(prefix="sherlock_")
        json_output_path = os.path.join(tmp_dir, f"{clean_user}.json")

        try:
            res = await run_safe_subprocess(
                executable_name="sherlock",
                args=[
                    clean_user,
                    "--json", json_output_path,
                    "--timeout", "5",
                    "--no-color",
                    "--print-found",
                ],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )

            # Check for challenge/rate-limit in stderr
            combined = (res.stdout + res.stderr).lower()
            if any(sig in combined for sig in _CHALLENGE_SIGNALS):
                return [self._make_challenge_finding(
                    investigation_id, indicator_id, indicator_type, clean_user,
                )]

            # Parse JSON file
            raw_data: dict = {}
            try:
                if os.path.isfile(json_output_path):
                    with open(json_output_path, encoding="utf-8") as f:
                        raw_data = json.load(f)
            except (json.JSONDecodeError, OSError) as e:
                logger.warning("[Sherlock] JSON parse failed, falling back to stdout: %s", e)
                return await self._run_stdout_mode(
                    investigation_id, indicator_id, indicator_type, clean_user
                )

            return self._parse_json_results(
                raw_data, investigation_id, indicator_id, indicator_type,
                clean_user, res.duration_seconds,
            )
        finally:
            # Always clean up temp output file
            try:
                if os.path.isfile(json_output_path):
                    os.unlink(json_output_path)
                os.rmdir(tmp_dir)
            except OSError:
                pass

    async def _run_stdout_mode(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        clean_user: str,
    ) -> list[NormalizedFinding]:
        """Runs sherlock parsing [+] stdout lines. Fallback for older versions."""
        res = await run_safe_subprocess(
            executable_name="sherlock",
            args=[clean_user, "--print-found", "--timeout", "5"],
            timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
        )

        combined = (res.stdout + res.stderr).lower()
        if any(sig in combined for sig in _CHALLENGE_SIGNALS):
            return [self._make_challenge_finding(
                investigation_id, indicator_id, indicator_type, clean_user,
            )]

        findings: list[NormalizedFinding] = []
        seen_urls: set[str] = set()

        for line in res.stdout.splitlines():
            line_str = line.strip()
            if line_str.startswith("[+]"):
                parts = line_str[3:].split(":", 1)
                if len(parts) == 2:
                    site_name = parts[0].strip()
                    profile_url = parts[1].strip()
                    if not profile_url.startswith("http") or profile_url in seen_urls:
                        continue
                    seen_urls.add(profile_url)
                    if len(findings) >= settings.MAX_FINDINGS_PER_PROVIDER:
                        break
                    findings.append(self._make_finding(
                        investigation_id, indicator_id, indicator_type, clean_user,
                        site_name, profile_url, res.duration_seconds,
                    ))

        if not findings:
            findings.append(self._make_empty_finding(
                investigation_id, indicator_id, indicator_type, clean_user, res.duration_seconds,
            ))
        return findings

    def _parse_json_results(
        self,
        data: dict,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        clean_user: str,
        duration: float,
    ) -> list[NormalizedFinding]:
        """Parses sherlock JSON output into NormalizedFindings."""
        findings: list[NormalizedFinding] = []
        seen_urls: set[str] = set()

        # JSON format: { "SiteName": { "url_user": "...", "status": "Claimed" | "Available" }, ... }
        for site_name, site_data in data.items():
            if not isinstance(site_data, dict):
                continue
            status_val = str(site_data.get("status", "")).lower()
            if "claimed" not in status_val and "found" not in status_val:
                continue

            profile_url = (
                site_data.get("url_user", "")
                or site_data.get("url", "")
                or site_data.get("profile_url", "")
            )
            if not profile_url or not str(profile_url).startswith("http"):
                continue
            if profile_url in seen_urls:
                continue
            seen_urls.add(profile_url)
            if len(findings) >= settings.MAX_FINDINGS_PER_PROVIDER:
                break

            findings.append(self._make_finding(
                investigation_id, indicator_id, indicator_type, clean_user,
                str(site_name), str(profile_url), duration,
            ))

        if not findings:
            findings.append(self._make_empty_finding(
                investigation_id, indicator_id, indicator_type, clean_user, duration,
            ))
        return findings

    def _make_finding(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        username: str,
        site_name: str,
        profile_url: str,
        duration: float,
    ) -> NormalizedFinding:
        return NormalizedFinding(
            investigation_id=investigation_id,
            indicator_id=indicator_id,
            provider="sherlock",
            category="username",
            input_type=indicator_type,
            input_hash=compute_sha256(username),
            status="success",
            source_url=profile_url,
            observed_value=f"Public profile on {site_name}: {profile_url}",
            data={
                "platform": site_name,
                "profile_url": profile_url,
                "username": username,
                "scan_duration_seconds": duration,
            },
            evidence=[
                EvidenceItem(
                    type="url",
                    value=profile_url,
                    source=f"sherlock ({site_name})",
                )
            ],
            confidence_label="possible_lead",
            confidence_reason=(
                "Public social platform profile exists with matching username. "
                "Verification required."
            ),
            warnings=[
                "Username match does not establish real identity, ownership, or fraud liability.",
                "False positives may occur on platforms that reserve or redirect unused handles.",
                "Username reuse across platforms does not prove these accounts belong to the same person.",
            ],
            identity_claim=False,
        )

    def _make_empty_finding(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        username: str,
        duration: float,
    ) -> NormalizedFinding:
        return NormalizedFinding(
            investigation_id=investigation_id,
            indicator_id=indicator_id,
            provider="sherlock",
            category="username",
            input_type=indicator_type,
            input_hash=compute_sha256(username),
            status="empty",
            observed_value=f"No public social profiles found for username '{username}'",
            data={"username": username, "scan_duration_seconds": duration},
            confidence_label="unverified",
            confidence_reason="No matching profile discovered in checked public targets.",
            warnings=[
                "Absence of result does not prove the handle does not exist on unchecked services."
            ],
            identity_claim=False,
        )

    def _make_challenge_finding(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        username: str,
    ) -> NormalizedFinding:
        return NormalizedFinding(
            investigation_id=investigation_id,
            indicator_id=indicator_id,
            provider="sherlock",
            category="username",
            input_type=indicator_type,
            input_hash=compute_sha256(username),
            status="rate_limited",
            observed_value=(
                "Sherlock scan paused: rate-limit or CAPTCHA detected on one or more sources. "
                "No automated bypass performed."
            ),
            confidence_label="unverified",
            confidence_reason="Source challenge detected — scan stopped for affected sites.",
            warnings=[
                "Rate-limit or CAPTCHA detected. Scan stopped — no automated retry performed.",
                "Partial results from non-blocked sources may still be available.",
            ],
            identity_claim=False,
        )

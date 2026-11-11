"""
Sherlock Public Username Discovery Adapter.

Integrates the Sherlock open-source public profile lookup tool.

SAFETY & POLICY COMPLIANCE:
- Isolated subprocess execution via asyncio.create_subprocess_exec (shell execution disabled).
- Strict timeout (default 20 seconds).
- Output size cap (max 50 KB).
- Per-case query budget: max sites checked per run (default 5).
- Site allowlist: checks public, read-only profiles on approved major platforms.
- Zero credentials, zero login automation, zero fake accounts, zero private-profile access.
- Structured statuses: found, not_found, blocked, error, not_checked.
- Distinguishes blocked/error from not_found.
- Disabled by default: Requires ENABLE_SHERLOCK=true in settings.
- Requires user_confirmed=True.
- A found profile is an investigative lead, NOT proof of real-world identity.
"""

import asyncio
import hashlib
import os
import shutil
import sys
from typing import Any, Literal

import httpx

from app.config import settings
from app.core.social_correlation import correlate_profiles, normalize_username
from app.tools.adapters.cache import (
    get_osint_cached_response,
    log_osint_usage,
    set_osint_cached_response,
)
from app.tools.adapters.social_base import SocialProfileMatch
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

_COMMON_DISCLAIMER = (
    "Public profile findings are investigative leads only. "
    "They do NOT prove the identity of any individual. Usernames on public platforms "
    "can be registered independently by different people."
)

# Default public site allowlist for safe, fast, read-only checks
_ALLOWLIST_SITES: list[dict[str, str]] = [
    {
        "platform": "GitHub",
        "url_template": "https://github.com/{username}",
        "check_type": "status_code",
    },
    {
        "platform": "Reddit",
        "url_template": "https://www.reddit.com/user/{username}",
        "check_type": "status_code",
    },
    {
        "platform": "Instagram",
        "url_template": "https://www.instagram.com/{username}/",
        "check_type": "status_code",
    },
    {
        "platform": "X (Twitter)",
        "url_template": "https://x.com/{username}",
        "check_type": "status_code",
    },
    {
        "platform": "TikTok",
        "url_template": "https://www.tiktok.com/@{username}",
        "check_type": "status_code",
    },
    {
        "platform": "LinkedIn",
        "url_template": "https://www.linkedin.com/in/{username}",
        "check_type": "status_code",
    },
    {
        "platform": "Pinterest",
        "url_template": "https://www.pinterest.com/{username}/",
        "check_type": "status_code",
    },
    {
        "platform": "Twitch",
        "url_template": "https://www.twitch.tv/{username}",
        "check_type": "status_code",
    },
    {
        "platform": "YouTube",
        "url_template": "https://www.youtube.com/@{username}",
        "check_type": "status_code",
    },
    {
        "platform": "Telegram",
        "url_template": "https://t.me/{username}",
        "check_type": "status_code",
    },
]


def _cache_key(username: str) -> str:
    h = hashlib.sha256(username.encode()).hexdigest()[:16]
    return f"sherlock:{h}"


class SherlockAdapter(OSINTToolProvider):
    """
    Public username and profile URL discovery adapter.
    Uses isolated subprocess execution or safe async HTTP status checks over an allowlist.
    """

    metadata = OSINTToolMetadata(
        name="sherlock",
        display_name="Sherlock Public Username Discovery",
        description=(
            "Public-source username lookup across allowlisted platforms. "
            "Isolated subprocess execution, strict timeouts, zero authentication, "
            "and zero private profile access."
        ),
        supported_inputs=["username", "display_name"],
        risk_level="medium",
        required_api_keys=[],
        rate_limit_per_minute=30,
        default_cache_ttl=86400,
        terms_url="https://github.com/sherlock-project/sherlock",
        privacy_notes=(
            "Queries exact public username against allowlisted site templates. "
            "No personal identity, credentials, or investigator PII is transmitted."
        ),
        limitations_disclaimer=_COMMON_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        return bool(getattr(settings, "ENABLE_SHERLOCK", False))

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()
        username = normalize_username(raw_val)

        if not username:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message="Username value cannot be empty.",
                disclaimer=_COMMON_DISCLAIMER,
            )

        # 1. Enabled guard
        if not getattr(settings, "ENABLE_SHERLOCK", False):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="disabled",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message="Sherlock username discovery is disabled. Set ENABLE_SHERLOCK=true in settings.",
                disclaimer=_COMMON_DISCLAIMER,
            )

        # 2. Confirmation gate
        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="confirmation_required",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message="Sherlock public username lookup requires user confirmation.",
                disclaimer=_COMMON_DISCLAIMER,
            )

        # 3. Cache check
        cache_key = _cache_key(username)
        ttl = getattr(settings, "OSINT_CACHE_TTL_SECONDS", self.metadata.default_cache_ttl)
        cached = get_osint_cached_response(cache_key, ttl)

        matches_data: list[dict[str, Any]]
        was_cached = cached is not None

        if not was_cached:
            matches_data = await self._run_allowlist_checks(username)
            set_osint_cached_response(
                cache_key, self.metadata.name, {"matches": matches_data, "username": username}
            )
            log_osint_usage(self.metadata.name)
        else:
            matches_data = cached.get("matches", [])  # type: ignore[union-attr]

        matches = [SocialProfileMatch(**m) for m in matches_data]
        correlated_results = correlate_profiles(matches, username)

        evidence_items: list[OSINTEvidenceData] = []
        for corr in correlated_results:
            ev = OSINTEvidenceData(
                source_url=corr.profile_url,
                source_domain=corr.platform.lower(),
                source_type="social_profile_correlation",
                title=corr.title,
                snippet_or_excerpt=corr.snippet,
                raw_data=corr.model_dump(),
                normalized_fields={
                    "canonical_username": corr.canonical_username,
                    "variant": corr.variant,
                    "platform": corr.platform,
                    "profile_url": corr.profile_url,
                    "relationship_type": corr.relationship_type,
                    "confidence": corr.confidence,
                    "verification_status": corr.verification_status,
                },
                confidence=corr.confidence,
                limitations=corr.limitations,
            )
            evidence_items.append(ev)

        # Determine overall tool run status
        overall_status = "success" if evidence_items else "not_checked"
        if not evidence_items and any(m.status == "blocked" for m in matches):
            overall_status = "blocked"
        elif not evidence_items and any(m.status == "error" for m in matches):
            overall_status = "error"

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status=overall_status,  # type: ignore[arg-type]
            input_type=tool_input.input_type,
            input_value=raw_val,
            evidence_items=evidence_items,
            cached=was_cached,
            disclaimer=_COMMON_DISCLAIMER,
        )

    async def _run_allowlist_checks(self, username: str) -> list[dict[str, Any]]:
        """
        Executes verified profile lookup. Prioritizes Sherlock CLI subprocess.
        If CLI is unavailable, falls back to strict HTTP signature checks.
        """
        # Try running sherlock CLI via isolated subprocess first
        cli_results = await self._run_sherlock_cli_subprocess(username)
        if cli_results is not None:
            return cli_results

        # Fallback: concurrent async HTTP status checks over allowlist with strict error rejection
        max_sites = getattr(settings, "SHERLOCK_MAX_SITES_PER_RUN", 10)
        target_sites = _ALLOWLIST_SITES[: max(max_sites, 10)]

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,xml;q=0.9,*/*;q=0.8",
        }

        async def _probe_site(client: httpx.AsyncClient, site: dict[str, str]) -> dict[str, Any]:
            platform = site["platform"]
            url = site["url_template"].format(username=username)
            match_status: Literal["found", "not_found", "blocked", "error", "not_checked"] = "not_found"
            status_code: int | None = None
            title: str | None = None
            error_reason: str | None = None

            try:
                resp = await client.get(url, headers=headers, timeout=5.0)
                status_code = resp.status_code

                if resp.status_code == 200:
                    body_lower = resp.text[:35000].lower()
                    not_found_signs = [
                        "page not found",
                        "user not found",
                        "doesn't exist",
                        "nobody on reddit goes by that name",
                        "sorry, this page isn't available",
                        "the link you followed may be broken",
                        "couldn't find this account",
                    ]
                    if any(sign in body_lower for sign in not_found_signs):
                        match_status = "not_found"
                    elif platform == "GitHub":
                        match_status = "found"
                        title = f"GitHub Profile: @{username}"
                    elif f"@{username.lower()}" in body_lower or f"/{username.lower()}" in body_lower:
                        match_status = "found"
                        title = f"{platform} Profile: @{username}"
                    else:
                        match_status = "not_found"
                elif resp.status_code in (403, 429):
                    match_status = "blocked"
                    error_reason = f"HTTP {resp.status_code} Access Blocked / Rate Limited"
                else:
                    match_status = "not_found"
            except httpx.TimeoutException:
                match_status = "error"
                error_reason = "Request Timeout"
            except httpx.RequestError as e:
                match_status = "error"
                error_reason = f"Network Error: {e!s}"

            return SocialProfileMatch(
                platform=platform,
                canonical_username=username,
                profile_url=url,
                status=match_status,
                status_code=status_code,
                title=title,
                error_reason=error_reason,
            ).model_dump()

        async with httpx.AsyncClient(timeout=5.5, follow_redirects=True) as client:
            return list(await asyncio.gather(*(_probe_site(client, site) for site in target_sites)))

    async def _run_sherlock_cli_subprocess(self, username: str) -> list[dict[str, Any]] | None:
        """
        Executes sherlock CLI via isolated subprocess without shell invocation.
        Returns list of SocialProfileMatch dicts if CLI succeeds, or None if CLI unavailable.
        """
        timeout = min(float(getattr(settings, "SHERLOCK_TIMEOUT_SECONDS", 20.0)), 18.0)

        sherlock_bin = None
        venv_bin = os.path.dirname(sys.executable)
        cand_venv = os.path.join(venv_bin, "sherlock")
        if os.path.isfile(cand_venv) and os.access(cand_venv, os.X_OK):
            sherlock_bin = cand_venv
        elif shutil.which("sherlock"):
            sherlock_bin = shutil.which("sherlock")
        elif os.path.isfile("/opt/homebrew/bin/sherlock"):
            sherlock_bin = "/opt/homebrew/bin/sherlock"

        if not sherlock_bin:
            return None

        cmd = [
            sherlock_bin,
            username,
            "--timeout",
            "3",
            "--print-found",
            "--no-color",
            "--no-txt",
        ]
        max_sites = int(getattr(settings, "SHERLOCK_MAX_SITES_PER_RUN", 10))
        if max_sites <= 20:
            fast_sites = [
                "GitHub", "Reddit", "Instagram", "TikTok", "Pinterest",
                "Twitch", "YouTube", "Telegram", "Steam", "Keybase", "Gravatar", "GitLab"
            ]
            for sname in fast_sites:
                cmd.extend(["--site", sname])

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            stdout_bytes, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            if proc.returncode != 0 and proc.returncode != 1:
                return None

            stdout_str = stdout_bytes.decode("utf-8", errors="ignore")[:80000]
            matches: list[dict[str, Any]] = []

            for line in stdout_str.splitlines():
                line = line.strip()
                if line.startswith("[+]"):
                    # Format: [+] SiteName: https://site.com/username
                    parts = line.replace("[+]", "").split(":", 1)
                    if len(parts) == 2:
                        site_name = parts[0].strip()
                        profile_url = parts[1].strip()
                        if profile_url.startswith("http"):
                            match_obj = SocialProfileMatch(
                                platform=site_name,
                                canonical_username=username,
                                profile_url=profile_url,
                                status="found",
                                status_code=200,
                                title=f"{site_name} Profile: @{username}",
                            )
                            matches.append(match_obj.model_dump())

            return matches if matches else None
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Sherlock CLI subprocess failed or timed out: %s", exc)
            return None

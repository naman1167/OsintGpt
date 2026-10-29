"""
OpenTrace Local — Holehe Local Tool Adapter.

Checks whether a user-supplied email address may be associated with
supported public services (no login, no OTP, no password reset, no brute force).

Default status: DISABLED.

Enable: set HOLEHE_ENABLED=true in .env

Rules:
- Single email per scan only.
- No account recovery, no login probing, no OTP requests.
- No bulk email lists.
- No CAPTCHA bypass.
- Results are service-presence leads only — not account ownership proof.
- identity_claim=False on every finding.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.normalization.normalizers import compute_sha256
from app.schemas.finding import EvidenceItem, NormalizedFinding
from app.security.subprocess_runner import run_safe_subprocess

logger = logging.getLogger(__name__)

_EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9_.+\-]+@[a-zA-Z0-9\-]+\.[a-zA-Z0-9.\-]+$")
_CHALLENGE_SIGNALS = ["rate limit", "captcha", "429", "403", "blocked", "too many"]


class HoleheAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="holehe",
        name="Holehe Email-to-Service Presence Checker",
        category="email",
        executable_name="holehe",
        supported_indicators=["email"],
        is_network_enabled=True,
        docs_url="https://github.com/megadose/holehe",
        terms_url="https://github.com/megadose/holehe/blob/master/LICENSE",
        free_tier_status="Open Source (AGPL-3.0) — install: pip install holehe",
        privacy_notes=(
            "Checks whether an email may be registered on supported public services by "
            "observing registration-page responses. No login, no OTP, no password-reset flows. "
            "One email per scan."
        ),
        limitations=(
            "A service-presence signal does NOT prove the email owner is the same person as "
            "the investigation target, nor does it prove account ownership or any fraudulent activity. "
            "False positives occur when services do not distinguish registered from unregistered emails."
        ),
        enabled_by_default=False,
    )

    def is_installed(self) -> bool:
        return shutil.which("holehe") is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                ["holehe", "--version"], capture_output=True, text=True, timeout=5, check=False
            )
            return (res.stdout.strip() or res.stderr.strip())[:80] or "holehe"
        except Exception:
            return "unknown"

    def get_status(self) -> str:
        if not settings.HOLEHE_ENABLED:
            return "disabled"
        if not self.is_installed():
            return "not_configured"
        return "available"

    def _disabled_finding(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_value: str,
        reason: str,
        status: str = "disabled",
    ) -> NormalizedFinding:
        return NormalizedFinding(
            investigation_id=investigation_id,
            indicator_id=indicator_id,
            provider="holehe",
            category="email",
            input_type="email",
            input_hash=compute_sha256(indicator_value),
            status=status,
            observed_value=reason,
            data={"reason": reason},
            confidence_label="unverified",
            confidence_reason="Tool not available or disabled.",
            warnings=[
                "Set HOLEHE_ENABLED=true in .env to enable.",
                "Email service-presence does NOT prove account ownership.",
            ],
            identity_claim=False,
        )

    async def run(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        # 1. Enabled check
        if not settings.HOLEHE_ENABLED:
            return [self._disabled_finding(
                investigation_id, indicator_id, indicator_value,
                "Holehe is disabled. Set HOLEHE_ENABLED=true in .env to enable.",
            )]

        # 2. Install check
        if not self.is_installed():
            return [self._disabled_finding(
                investigation_id, indicator_id, indicator_value,
                "Holehe is not installed. Run: pip install holehe",
                status="not_configured",
            )]

        # 3. Validate email format
        clean_email = indicator_value.strip().lower()
        if not _EMAIL_PATTERN.match(clean_email):
            return [NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="holehe",
                category="email",
                input_type=indicator_type,
                input_hash=compute_sha256(indicator_value),
                status="error",
                observed_value="Invalid email format — scan rejected.",
                confidence_label="unverified",
                confidence_reason="Input failed RFC-5321 email format validation.",
                warnings=["Only valid email addresses accepted."],
                identity_claim=False,
            )]

        input_hash = compute_sha256(clean_email)

        # 4. Run holehe with JSON output
        try:
            res = await run_safe_subprocess(
                executable_name="holehe",
                args=[clean_email, "--json", "--no-color"],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            logger.warning("[Holehe] Execution error: %s", exc)
            return [NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="holehe",
                category="email",
                input_type=indicator_type,
                input_hash=input_hash,
                status="error",
                observed_value=f"Holehe execution error: {exc}",
                confidence_label="unverified",
                confidence_reason="Unexpected error during execution.",
                warnings=["Check Holehe installation."],
                identity_claim=False,
            )]

        combined = (res.stdout + res.stderr).lower()

        # 5. Challenge detection
        if any(sig in combined for sig in _CHALLENGE_SIGNALS):
            return [NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="holehe",
                category="email",
                input_type=indicator_type,
                input_hash=input_hash,
                status="rate_limited",
                observed_value="Holehe scan paused: rate-limit or challenge detected. No bypass performed.",
                confidence_label="unverified",
                confidence_reason="Source challenge — scan stopped.",
                warnings=["Rate-limit detected. No retry, no bypass."],
                identity_claim=False,
            )]

        # 6. Parse JSON output
        findings: list[NormalizedFinding] = []
        try:
            # Holehe JSON: list of {"name": "service", "exists": true, "emailrecovery": ..., "phoneNumber": ...}
            data = json.loads(res.stdout)
            if not isinstance(data, list):
                data = []
        except (json.JSONDecodeError, ValueError):
            # Fallback: parse stdout for "[+] service" lines
            data = []
            for line in res.stdout.splitlines():
                line_s = line.strip()
                if line_s.startswith("[+]"):
                    service_name = line_s[3:].split(":")[0].strip()
                    if service_name:
                        data.append({"name": service_name, "exists": True})

        registered_services: list[dict] = [
            item for item in data
            if isinstance(item, dict) and item.get("exists") is True
        ]

        for item in registered_services[:settings.MAX_FINDINGS_PER_PROVIDER]:
            service_name = str(item.get("name", "unknown"))
            findings.append(NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="holehe",
                category="email",
                input_type=indicator_type,
                input_hash=input_hash,
                status="success",
                source_url=f"https://{''.join(c for c in service_name.lower() if c.isalnum())}.com",
                observed_value=f"Email may be registered on: {service_name}",
                data={
                    "service": service_name,
                    "presence_signal": True,
                    "duration_seconds": res.duration_seconds,
                },
                evidence=[EvidenceItem(
                    type="local_tool_output",
                    value=service_name,
                    source=f"holehe ({service_name})",
                )],
                confidence_label="possible_lead",
                confidence_reason=(
                    "Registration-page response indicates email may be associated with this service. "
                    "Requires manual verification."
                ),
                warnings=[
                    "Service presence does NOT prove account ownership or that this person is the account holder.",
                    "False positives occur on services that do not distinguish registered emails.",
                    "No login, no OTP, no password-reset was performed.",
                ],
                identity_claim=False,
            ))

        if not findings:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="holehe",
                category="email",
                input_type=indicator_type,
                input_hash=input_hash,
                status="empty",
                observed_value="No service registrations detected for this email.",
                data={"duration_seconds": res.duration_seconds},
                confidence_label="unverified",
                confidence_reason="No matching service presence signals found.",
                warnings=["Absence of result does not prove email is unused on unchecked services."],
                identity_claim=False,
            ))

        return findings

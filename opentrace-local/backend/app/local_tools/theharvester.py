"""
OpenTrace Local — theHarvester Local Tool Adapter.

Passive public email, subdomain, and hostname discovery using theHarvester.
Passive sources only — no active DNS brute force, no credential discovery.

Default status: DISABLED. Requires authorization declaration for domain scans.
Enable: THEHARVESTER_ENABLED=true in .env
"""

from __future__ import annotations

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

# Passive-only sources — never DNS brute-force or active probing sources
_PASSIVE_SOURCES = "bing,certspotter,crtsh,dnsdumpster,hackertarget,rapiddns,securitytrails,threatminer"

_CHALLENGE_SIGNALS = ["rate limit", "captcha", "403", "429", "blocked", "too many"]
_EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9.\-]+")
_HOST_RE = re.compile(r"(?:[a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,}")


class TheHarvesterAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="theharvester",
        name="theHarvester Passive Domain/Email Harvester",
        category="domain",
        executable_name="theharvester",
        supported_indicators=["domain", "email"],
        is_network_enabled=True,
        docs_url="https://github.com/laramies/theHarvester",
        terms_url="https://github.com/laramies/theHarvester/blob/master/LICENSE",
        free_tier_status="Open Source (GPL-2.0) — install: pip install theharvester",
        privacy_notes=(
            "Queries only passive public sources (certificate transparency, public search engines). "
            "No DNS brute force, no active enumeration, no credential discovery."
        ),
        limitations=(
            "Results are publicly available data only. Authorization declaration required "
            "for domain-focused scans. No guarantee of completeness."
        ),
        enabled_by_default=False,
    )

    def is_installed(self) -> bool:
        return shutil.which("theharvester") is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                ["theharvester", "--version"], capture_output=True, text=True, timeout=5, check=False
            )
            return (res.stdout.strip() or res.stderr.strip())[:80] or "theharvester"
        except Exception:
            return "unknown"

    def get_status(self) -> str:
        if not settings.THEHARVESTER_ENABLED:
            return "disabled"
        if not self.is_installed():
            return "not_configured"
        return "available"

    def _blocked(self, investigation_id: str, indicator_id: str, indicator_type: str,
                 indicator_value: str, reason: str, status: str = "disabled") -> list[NormalizedFinding]:
        return [NormalizedFinding(
            investigation_id=investigation_id, indicator_id=indicator_id,
            provider="theharvester", category="domain", input_type=indicator_type,
            input_hash=compute_sha256(indicator_value), status=status,
            observed_value=reason, confidence_label="unverified",
            confidence_reason="Tool blocked by policy.", identity_claim=False,
            warnings=["Set THEHARVESTER_ENABLED=true and provide authorization declaration."],
        )]

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        if not settings.THEHARVESTER_ENABLED:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "theHarvester is disabled. Set THEHARVESTER_ENABLED=true in .env.")
        if not self.is_installed():
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "theHarvester not installed. Run: pip install theharvester",
                                 status="not_configured")

        # Extract domain from email if needed
        target = indicator_value.strip().lower()
        if indicator_type == "email" and "@" in target:
            target = target.split("@")[1]

        input_hash = compute_sha256(target)

        try:
            res = await run_safe_subprocess(
                executable_name="theharvester",
                args=["-d", target, "-b", _PASSIVE_SOURCES, "-f", "/tmp/theharvester_out", "-l", "50"],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 f"Execution error: {exc}", status="error")

        combined = (res.stdout + res.stderr).lower()
        if any(sig in combined for sig in _CHALLENGE_SIGNALS):
            return [NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="theharvester", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="rate_limited",
                observed_value="theHarvester paused: rate-limit detected. No bypass performed.",
                confidence_label="unverified", confidence_reason="Source challenge.",
                warnings=["Rate-limit. No retry, no bypass."], identity_claim=False,
            )]

        findings: list[NormalizedFinding] = []
        seen: set[str] = set()

        # Extract emails
        emails = list(set(_EMAIL_RE.findall(res.stdout)))[:settings.MAX_FINDINGS_PER_PROVIDER]
        for email in emails:
            if email in seen:
                continue
            seen.add(email)
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="theharvester", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="success",
                observed_value=f"Public email harvested: {email}",
                data={"type": "email", "value": email, "source_domain": target,
                      "duration_seconds": res.duration_seconds},
                evidence=[EvidenceItem(type="local_tool_output", value=email, source="theharvester")],
                confidence_label="possible_lead",
                confidence_reason="Email found in public passive sources for this domain.",
                warnings=[
                    "Public email does not prove the domain owner is the investigation target.",
                    "Passive sources only — no brute force performed.",
                ],
                identity_claim=False,
            ))

        # Extract hostnames
        hosts = list(set(_HOST_RE.findall(res.stdout)))
        for host in hosts[:settings.DOMAIN_TOOL_RESULT_CAP]:
            if host in seen or not host.endswith(target):
                continue
            seen.add(host)
            if len(findings) >= settings.DOMAIN_TOOL_RESULT_CAP:
                break
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="theharvester", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="success",
                observed_value=f"Public hostname discovered: {host}",
                data={"type": "hostname", "value": host, "source_domain": target},
                evidence=[EvidenceItem(type="local_tool_output", value=host, source="theharvester")],
                confidence_label="observed",
                confidence_reason="Hostname found in public passive sources.",
                warnings=["Passive discovery only. Authorization required for further active probing."],
                identity_claim=False,
            ))

        if not findings:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="theharvester", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="empty",
                observed_value=f"No public data harvested for domain: {target}",
                data={"duration_seconds": res.duration_seconds},
                confidence_label="unverified", confidence_reason="No results from passive sources.",
                warnings=["No results do not confirm absence of public data elsewhere."],
                identity_claim=False,
            ))

        return findings

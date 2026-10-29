"""
OpenTrace Local — Amass Local Tool Adapter.

Passive subdomain enumeration using OWASP Amass.
Passive mode ONLY — no active DNS brute force, no port scanning.

Default status: DISABLED. Requires authorization declaration.
Enable: AMASS_ENABLED=true in .env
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

_DOMAIN_RE = re.compile(r"^(?:[a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,}$")
_SUBDOMAIN_LINE = re.compile(r"(?:[a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,}")


class AmassAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="amass",
        name="Amass Passive Subdomain Enumerator",
        category="domain",
        executable_name="amass",
        supported_indicators=["domain"],
        is_network_enabled=True,
        docs_url="https://github.com/owasp-amass/amass",
        terms_url="https://github.com/owasp-amass/amass/blob/master/LICENSE",
        free_tier_status="Open Source (Apache-2.0) — install: go install github.com/owasp-amass/amass/v4/...@latest",
        privacy_notes=(
            "Queries only passive public sources (DNS records, certificate transparency, "
            "public threat intel APIs). No active DNS brute-force or port scanning."
        ),
        limitations=(
            "Passive mode may miss private subdomains. One domain per scan. "
            "Authorization required for the assessed domain."
        ),
        enabled_by_default=False,
    )

    def is_installed(self) -> bool:
        return shutil.which("amass") is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                ["amass", "-version"], capture_output=True, text=True, timeout=5, check=False
            )
            return (res.stdout.strip() or res.stderr.strip())[:80] or "amass"
        except Exception:
            return "unknown"

    def get_status(self) -> str:
        if not settings.AMASS_ENABLED:
            return "disabled"
        if not self.is_installed():
            return "not_configured"
        return "available"

    def _blocked(self, investigation_id: str, indicator_id: str, indicator_type: str,
                 value: str, reason: str, status: str = "disabled") -> list[NormalizedFinding]:
        return [NormalizedFinding(
            investigation_id=investigation_id, indicator_id=indicator_id,
            provider="amass", category="domain", input_type=indicator_type,
            input_hash=compute_sha256(value), status=status, observed_value=reason,
            confidence_label="unverified", confidence_reason="Tool blocked by policy.",
            warnings=["Set AMASS_ENABLED=true in .env and provide authorization declaration."],
            identity_claim=False,
        )]

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        if not settings.AMASS_ENABLED:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "Amass is disabled. Set AMASS_ENABLED=true in .env.")
        if not self.is_installed():
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "Amass not installed. Run: go install github.com/owasp-amass/amass/v4/...@latest",
                                 status="not_configured")

        target = indicator_value.strip().lower().lstrip("www.")
        if not _DOMAIN_RE.match(target):
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "Invalid domain format.", status="error")

        input_hash = compute_sha256(target)

        try:
            res = await run_safe_subprocess(
                executable_name="amass",
                args=["enum", "-passive", "-d", target, "-timeout", "2"],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 f"Execution error: {exc}", status="error")

        subdomains: set[str] = set()
        for line in res.stdout.splitlines():
            line = line.strip()
            m = _SUBDOMAIN_LINE.search(line)
            if m:
                sub = m.group(0).lower()
                if sub.endswith(f".{target}") or sub == target:
                    subdomains.add(sub)

        findings: list[NormalizedFinding] = []
        for sub in list(subdomains)[:settings.DOMAIN_TOOL_RESULT_CAP]:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="amass", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="success",
                source_url=f"https://{sub}",
                observed_value=f"Passive subdomain discovered: {sub}",
                data={
                    "subdomain": sub,
                    "parent_domain": target,
                    "source": "amass_passive",
                    "duration_seconds": res.duration_seconds,
                },
                evidence=[EvidenceItem(type="local_tool_output", value=sub, source="amass")],
                confidence_label="observed",
                confidence_reason="Subdomain found in passive public sources.",
                warnings=["Passive enumeration only. No active probing performed."],
                identity_claim=False,
            ))

        if not findings:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="amass", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="empty",
                observed_value=f"No passive subdomains found for: {target}",
                data={"duration_seconds": res.duration_seconds},
                confidence_label="unverified", confidence_reason="No passive results.",
                warnings=["Passive only. Active enumeration not performed."],
                identity_claim=False,
            ))

        return findings

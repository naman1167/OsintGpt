"""
OpenTrace Local — DNSTwist Local Tool Adapter.

Passive lookalike/typosquatting domain detection.
Generates candidate domains and optionally checks DNS resolution.

Default status: DISABLED.
Enable: DNSTWIST_ENABLED=true in .env

Rules:
- Accept one user-provided domain per scan.
- Do not register domains.
- No exploitation.
- Authorization declaration required.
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

_DOMAIN_RE = re.compile(r"^(?:[a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,}$")


class DNSTwistAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="dnstwist",
        name="DNSTwist Typosquatting Domain Detector",
        category="domain",
        executable_name="dnstwist",
        supported_indicators=["domain"],
        is_network_enabled=True,
        docs_url="https://github.com/elceef/dnstwist",
        terms_url="https://github.com/elceef/dnstwist/blob/master/LICENSE",
        free_tier_status="Open Source (Apache-2.0) — install: pip install dnstwist",
        privacy_notes=(
            "Generates typosquat/lookalike domain candidates and checks DNS resolution. "
            "No domains are registered or contacted beyond DNS queries. One domain per scan."
        ),
        limitations=(
            "Results are potential brand-abuse candidates. A DNS record does not prove intent "
            "or active use for phishing/fraud. Authorization required for the assessed domain."
        ),
        enabled_by_default=False,
    )

    def is_installed(self) -> bool:
        return shutil.which("dnstwist") is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                ["dnstwist", "--version"], capture_output=True, text=True, timeout=5, check=False
            )
            return (res.stdout.strip() or res.stderr.strip())[:80] or "dnstwist"
        except Exception:
            return "unknown"

    def get_status(self) -> str:
        if not settings.DNSTWIST_ENABLED:
            return "disabled"
        if not self.is_installed():
            return "not_configured"
        return "available"

    def _blocked(self, investigation_id: str, indicator_id: str, indicator_type: str,
                 value: str, reason: str, status: str = "disabled") -> list[NormalizedFinding]:
        return [NormalizedFinding(
            investigation_id=investigation_id, indicator_id=indicator_id,
            provider="dnstwist", category="domain", input_type=indicator_type,
            input_hash=compute_sha256(value), status=status, observed_value=reason,
            confidence_label="unverified", confidence_reason="Tool blocked by policy.",
            warnings=["Set DNSTWIST_ENABLED=true in .env."], identity_claim=False,
        )]

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        if not settings.DNSTWIST_ENABLED:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "DNSTwist is disabled. Set DNSTWIST_ENABLED=true in .env.")
        if not self.is_installed():
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "DNSTwist not installed. Run: pip install dnstwist",
                                 status="not_configured")

        target = indicator_value.strip().lower().lstrip("www.")
        if not _DOMAIN_RE.match(target):
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "Invalid domain format.", status="error")

        input_hash = compute_sha256(target)

        try:
            res = await run_safe_subprocess(
                executable_name="dnstwist",
                args=[target, "--format", "json", "--threads", "4"],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 f"Execution error: {exc}", status="error")

        try:
            candidates = json.loads(res.stdout)
            if not isinstance(candidates, list):
                candidates = []
        except (json.JSONDecodeError, ValueError):
            candidates = []

        findings: list[NormalizedFinding] = []
        for item in candidates[:settings.DOMAIN_TOOL_RESULT_CAP]:
            if not isinstance(item, dict):
                continue
            candidate_domain = item.get("domain-name", item.get("domain", ""))
            fuzzer = item.get("fuzzer", "unknown")
            dns_a = item.get("dns-a", item.get("a", []))
            dns_mx = item.get("dns-mx", item.get("mx", []))

            # Only report candidates that have DNS evidence (i.e., actually registered)
            if not dns_a and not dns_mx:
                continue

            if candidate_domain == target:
                continue  # Skip the original domain

            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="dnstwist", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="success",
                source_url=f"https://{candidate_domain}",
                observed_value=f"Lookalike domain detected ({fuzzer}): {candidate_domain}",
                data={
                    "candidate_domain": candidate_domain,
                    "fuzzer_type": fuzzer,
                    "original_domain": target,
                    "dns_a": dns_a if isinstance(dns_a, list) else [dns_a],
                    "dns_mx": dns_mx if isinstance(dns_mx, list) else [dns_mx],
                    "duration_seconds": res.duration_seconds,
                },
                evidence=[EvidenceItem(
                    type="url",
                    value=f"https://{candidate_domain}",
                    source=f"dnstwist ({fuzzer})",
                )],
                confidence_label="possible_lead",
                confidence_reason=(
                    "DNS-active lookalike domain detected using typosquatting analysis. "
                    "Requires manual investigation to determine intent."
                ),
                warnings=[
                    "A registered lookalike domain does not prove active phishing or fraud intent.",
                    "Many lookalike domains are defensive registrations by legitimate brand owners.",
                    "Manual verification of domain content required before any action.",
                ],
                identity_claim=False,
            ))

        if not findings:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="dnstwist", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="empty",
                observed_value=f"No DNS-active lookalike domains found for: {target}",
                data={"total_candidates": len(candidates), "duration_seconds": res.duration_seconds},
                confidence_label="unverified",
                confidence_reason="No active lookalike domains found in checked candidates.",
                warnings=["Inactive candidates (no DNS) are not reported by default."],
                identity_claim=False,
            ))

        return findings

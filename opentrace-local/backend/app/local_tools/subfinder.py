"""OpenTrace Local — Subfinder Adapter. Passive subdomain discovery."""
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

class SubfinderAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="subfinder", name="Subfinder Passive Subdomain Discovery",
        category="domain", executable_name="subfinder",
        supported_indicators=["domain"], is_network_enabled=True,
        docs_url="https://github.com/projectdiscovery/subfinder",
        terms_url="https://github.com/projectdiscovery/subfinder/blob/main/LICENSE.md",
        free_tier_status="Open Source (MIT) — install: go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest",
        privacy_notes="Passive subdomain discovery. No active probing or brute force.",
        limitations="Passive only. Results vary by API keys configured (optional).",
        enabled_by_default=False,
    )

    def is_installed(self) -> bool: return shutil.which("subfinder") is not None
    def get_version(self) -> str:
        if not self.is_installed(): return "not installed"
        try:
            r = subprocess.run(["subfinder", "-version"], capture_output=True, text=True, timeout=5, check=False)
            return (r.stdout.strip() or r.stderr.strip())[:80] or "subfinder"
        except Exception: return "unknown"
    def get_status(self) -> str:
        if not settings.SUBFINDER_ENABLED: return "disabled"
        return "available" if self.is_installed() else "not_configured"

    def _blocked(self, iid, lid, itype, val, reason, status="disabled"):
        return [NormalizedFinding(investigation_id=iid, indicator_id=lid, provider="subfinder",
            category="domain", input_type=itype, input_hash=compute_sha256(val), status=status,
            observed_value=reason, confidence_label="unverified", confidence_reason="Policy block.",
            warnings=["Set SUBFINDER_ENABLED=true in .env."], identity_claim=False)]

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        if not settings.SUBFINDER_ENABLED:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "Subfinder disabled. Set SUBFINDER_ENABLED=true in .env.")
        if not self.is_installed():
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "Subfinder not installed. Run: go install ...subfinder@latest",
                                 status="not_configured")
        target = indicator_value.strip().lower().lstrip("www.")
        if not _DOMAIN_RE.match(target):
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "Invalid domain format.", status="error")
        input_hash = compute_sha256(target)
        try:
            res = await run_safe_subprocess(
                executable_name="subfinder",
                args=["-d", target, "-silent", "-o", "-"],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 f"Error: {exc}", status="error")

        findings: list[NormalizedFinding] = []
        seen: set[str] = set()
        for line in res.stdout.splitlines():
            sub = line.strip().lower()
            if not sub or sub in seen or not _DOMAIN_RE.match(sub): continue
            if not (sub.endswith(f".{target}") or sub == target): continue
            seen.add(sub)
            if len(findings) >= settings.DOMAIN_TOOL_RESULT_CAP: break
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="subfinder", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="success", source_url=f"https://{sub}",
                observed_value=f"Passive subdomain: {sub}",
                data={"subdomain": sub, "parent_domain": target, "duration_seconds": res.duration_seconds},
                evidence=[EvidenceItem(type="local_tool_output", value=sub, source="subfinder")],
                confidence_label="observed", confidence_reason="Found in passive public sources.",
                warnings=["Passive discovery only."], identity_claim=False,
            ))
        if not findings:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="subfinder", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="empty",
                observed_value=f"No passive subdomains found for: {target}",
                data={"duration_seconds": res.duration_seconds},
                confidence_label="unverified", confidence_reason="No passive results.",
                warnings=["Passive only."], identity_claim=False,
            ))
        return findings

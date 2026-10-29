"""OpenTrace Local — SpiderFoot CLI/Safe-Profile Adapter.
CLI/JSON output only. No SpiderFoot web UI embedded. Safe passive profiles only.
Default status: DISABLED. SPIDERFOOT_ENABLED=true required.
"""
from __future__ import annotations

import json
import logging
import shutil
import subprocess

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.normalization.normalizers import compute_sha256
from app.schemas.finding import EvidenceItem, NormalizedFinding
from app.security.subprocess_runner import run_safe_subprocess

logger = logging.getLogger(__name__)

# Safe passive module list — no active scan, no exploit, no dark-web by default
_SAFE_MODULES = "sfp_certspotter,sfp_crtsh,sfp_dnsresolve,sfp_whois,sfp_haveibeenpwned,sfp_threatminer"

_INPUT_TYPE_MAP = {
    "domain": "INTERNET_NAME",
    "email": "EMAILADDR",
    "username": "USERNAME",
    "ip": "IP_ADDRESS",
}

class SpiderFootAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="spiderfoot", name="SpiderFoot OSINT Automation (Safe Profiles)",
        category="domain", executable_name="spiderfoot",
        supported_indicators=["domain", "email", "username", "ip"], is_network_enabled=True,
        docs_url="https://github.com/smicallef/spiderfoot",
        terms_url="https://github.com/smicallef/spiderfoot/blob/master/LICENSE",
        free_tier_status="Open Source (MIT) — install: pip install spiderfoot",
        privacy_notes="CLI/JSON safe profiles only. No active scan, no exploit, no dark-web modules.",
        limitations="Safe profile subset only. Full module ecosystem not exposed.",
        enabled_by_default=False,
    )
    def is_installed(self) -> bool: return shutil.which("spiderfoot") is not None
    def get_version(self) -> str:
        if not self.is_installed(): return "not installed"
        try:
            r = subprocess.run(["spiderfoot", "-v"], capture_output=True, text=True, timeout=5, check=False)
            return (r.stdout.strip() or r.stderr.strip())[:80] or "spiderfoot"
        except Exception: return "unknown"
    def get_status(self) -> str:
        if not settings.SPIDERFOOT_ENABLED: return "disabled"
        return "available" if self.is_installed() else "not_configured"

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        input_hash = compute_sha256(indicator_value)
        if not settings.SPIDERFOOT_ENABLED:
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="spiderfoot", category="domain", input_type=indicator_type, input_hash=input_hash,
                status="disabled", observed_value="SpiderFoot disabled. Set SPIDERFOOT_ENABLED=true.",
                confidence_label="unverified", confidence_reason="Disabled.", identity_claim=False,
                warnings=["Authorization required for domain scans."])]
        if not self.is_installed():
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="spiderfoot", category="domain", input_type=indicator_type, input_hash=input_hash,
                status="not_configured", observed_value="SpiderFoot not installed. Run: pip install spiderfoot",
                confidence_label="unverified", confidence_reason="Not installed.", identity_claim=False, warnings=[])]

        sf_type = _INPUT_TYPE_MAP.get(indicator_type, "INTERNET_NAME")
        target = indicator_value.strip()
        try:
            res = await run_safe_subprocess(
                executable_name="spiderfoot",
                args=["-s", target, "-t", sf_type, "-m", _SAFE_MODULES, "-o", "json", "-q"],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )
            data = json.loads(res.stdout)
            if not isinstance(data, list): data = []
        except Exception as exc:
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="spiderfoot", category="domain", input_type=indicator_type, input_hash=input_hash,
                status="error", observed_value=f"Error: {exc}", confidence_label="unverified",
                confidence_reason="Execution error.", identity_claim=False, warnings=[])]

        findings: list[NormalizedFinding] = []
        for item in data[:settings.DOMAIN_TOOL_RESULT_CAP]:
            if not isinstance(item, dict): continue
            module = item.get("module", "unknown")
            event_type = item.get("type", "")
            event_data = item.get("data", "")
            source_url = item.get("source", "")
            if not event_data: continue
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="spiderfoot", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="success", source_url=source_url,
                observed_value=f"[{module}] {event_type}: {str(event_data)[:200]}",
                data={"module": module, "event_type": event_type, "event_data": str(event_data)[:500],
                      "source": source_url, "duration_seconds": res.duration_seconds},
                evidence=[EvidenceItem(type="local_tool_output", value=str(event_data)[:200], source=f"spiderfoot/{module}")],
                confidence_label="possible_lead",
                confidence_reason=f"Public passive module ({module}) result.",
                warnings=["Safe passive profile only. No active scan or exploit modules."],
                identity_claim=False,
            ))
        if not findings:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="spiderfoot", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="empty",
                observed_value=f"No results from SpiderFoot passive profile for: {target}",
                data={"duration_seconds": res.duration_seconds},
                confidence_label="unverified", confidence_reason="No passive results.", identity_claim=False, warnings=[],
            ))
        return findings

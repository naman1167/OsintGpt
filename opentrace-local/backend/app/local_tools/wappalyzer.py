"""OpenTrace Local — Wappalyzer CLI Adapter. Website tech identification, deduplicated with WhatWeb."""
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

class WappalyzerAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="wappalyzer", name="Wappalyzer Website Tech Identifier",
        category="url", executable_name="wappalyzer",
        supported_indicators=["url", "domain"], is_network_enabled=True,
        docs_url="https://github.com/chorsley/wappalyzer-cli",
        terms_url="https://www.wappalyzer.com/legal/terms/",
        free_tier_status="Open Source CLI — install: npm install -g wappalyzer-cli",
        privacy_notes="Single safe GET request. No crawling, no auth, no form submission.",
        limitations="Complements WhatWeb. Same tech reported by both is shown as corroborated.",
        enabled_by_default=False,
    )

    def is_installed(self) -> bool: return shutil.which("wappalyzer") is not None
    def get_version(self) -> str:
        if not self.is_installed(): return "not installed"
        try:
            r = subprocess.run(["wappalyzer", "--version"], capture_output=True, text=True, timeout=5, check=False)
            return (r.stdout.strip() or r.stderr.strip())[:80] or "wappalyzer"
        except Exception: return "unknown"
    def get_status(self) -> str:
        if not settings.WAPPALYZER_ENABLED: return "disabled"
        return "available" if self.is_installed() else "not_configured"

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        input_hash = compute_sha256(indicator_value)
        if not settings.WAPPALYZER_ENABLED:
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="wappalyzer", category="url", input_type=indicator_type, input_hash=input_hash,
                status="disabled", observed_value="Wappalyzer disabled. Set WAPPALYZER_ENABLED=true.",
                confidence_label="unverified", confidence_reason="Disabled.", identity_claim=False,
                warnings=["Set WAPPALYZER_ENABLED=true in .env."])]
        if not self.is_installed():
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="wappalyzer", category="url", input_type=indicator_type, input_hash=input_hash,
                status="not_configured", observed_value="Wappalyzer not installed. Run: npm install -g wappalyzer-cli",
                confidence_label="unverified", confidence_reason="Not installed.", identity_claim=False, warnings=[])]

        target = indicator_value.strip()
        if not target.startswith("http"):
            target = f"https://{target}"

        try:
            res = await run_safe_subprocess(
                executable_name="wappalyzer", args=[target],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )
            data = json.loads(res.stdout)
            techs = data.get("technologies", [])
        except Exception as exc:
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="wappalyzer", category="url", input_type=indicator_type, input_hash=input_hash,
                status="error", observed_value=f"Error: {exc}", confidence_label="unverified",
                confidence_reason="Execution error.", identity_claim=False, warnings=[])]

        if not techs:
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="wappalyzer", category="url", input_type=indicator_type, input_hash=input_hash,
                status="empty", observed_value=f"No technologies identified for: {target}",
                confidence_label="unverified", confidence_reason="No results.", identity_claim=False, warnings=[])]

        tech_names = [t.get("name", "") for t in techs if isinstance(t, dict)]
        return [NormalizedFinding(
            investigation_id=investigation_id, indicator_id=indicator_id,
            provider="wappalyzer", category="url", input_type=indicator_type,
            input_hash=input_hash, status="success", source_url=target,
            observed_value=f"Technologies: {', '.join(tech_names[:15])}",
            data={"target": target, "technologies": techs, "duration_seconds": res.duration_seconds},
            evidence=[EvidenceItem(type="url", value=target, source="wappalyzer")],
            confidence_label="observed",
            confidence_reason="Tech fingerprint from Wappalyzer pattern matching.",
            warnings=["Cross-check with WhatWeb. Same tech in both = corroborated observation."],
            identity_claim=False,
        )]

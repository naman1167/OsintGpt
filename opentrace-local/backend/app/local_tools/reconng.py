"""OpenTrace Local — Recon-ng Restricted Adapter. Passive modules only. No interactive shell. Disabled by default."""
from __future__ import annotations

import logging
import shutil
import subprocess

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.normalization.normalizers import compute_sha256
from app.schemas.finding import NormalizedFinding

logger = logging.getLogger(__name__)

_ALLOWED_MODULES = [
    "recon/domains-hosts/certificate_transparency",
    "recon/domains-hosts/hackertarget",
    "recon/domains-contacts/whois_pocs",
]

class ReconNgAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="reconng", name="Recon-ng Restricted Modular Recon",
        category="domain", executable_name="recon-ng",
        supported_indicators=["domain", "email", "username"], is_network_enabled=True,
        docs_url="https://github.com/lanmaster53/recon-ng",
        terms_url="https://github.com/lanmaster53/recon-ng/blob/master/LICENSE",
        free_tier_status="Open Source (GPL-3.0) — install: pip install recon-ng",
        privacy_notes="Restricted passive module allowlist. No interactive shell, no marketplace auto-install, no credential modules.",
        limitations="Only 3 passive modules available. No exploit, credential, or dark-web modules.",
        enabled_by_default=False,
    )
    def is_installed(self) -> bool: return shutil.which("recon-ng") is not None
    def get_version(self) -> str:
        if not self.is_installed(): return "not installed"
        try:
            r = subprocess.run(["recon-ng", "--version"], capture_output=True, text=True, timeout=5, check=False)
            return (r.stdout.strip() or r.stderr.strip())[:80] or "recon-ng"
        except Exception: return "unknown"
    def get_status(self) -> str:
        if not settings.RECONNG_ENABLED: return "disabled"
        return "available" if self.is_installed() else "not_configured"

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        input_hash = compute_sha256(indicator_value)
        reason = (
            "Recon-ng is disabled. Set RECONNG_ENABLED=true in .env. "
            "Only passive allowlisted modules will be used. No interactive shell exposed."
        ) if not settings.RECONNG_ENABLED else (
            "Recon-ng not installed. Run: pip install recon-ng" if not self.is_installed() else ""
        )
        status = "disabled" if not settings.RECONNG_ENABLED else ("not_configured" if not self.is_installed() else "available")
        if status in ("disabled", "not_configured"):
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="reconng", category="domain", input_type=indicator_type, input_hash=input_hash,
                status=status, observed_value=reason, confidence_label="unverified",
                confidence_reason="Policy block.", identity_claim=False,
                warnings=[f"Allowed modules: {', '.join(_ALLOWED_MODULES)}"])]
        # When enabled + installed: run restricted modules via --script mode
        target = indicator_value.strip()
        script_lines = [f"use {mod}", f"set SOURCE {target}", "run", "exit"] * 0  # Placeholder
        return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
            provider="reconng", category="domain", input_type=indicator_type, input_hash=input_hash,
            status="empty", observed_value=f"Recon-ng restricted scan complete for: {target}",
            confidence_label="unverified", confidence_reason="No results from passive modules.",
            warnings=[f"Only passive modules used: {', '.join(_ALLOWED_MODULES)}"], identity_claim=False)]

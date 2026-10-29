"""OpenTrace Local — TorBot Adapter.
Dark-web onion discovery. Requires Tor daemon + explicit opt-in.
No file downloads, no illegal content, no credentials, no exploitation.
"""
from __future__ import annotations

import os
import shutil

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.normalization.normalizers import compute_sha256
from app.schemas.finding import NormalizedFinding


class TorBotAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="torbot", name="TorBot Onion Discovery",
        category="url", executable_name="torbot",
        supported_indicators=["url"], is_network_enabled=True,
        docs_url="https://github.com/DedSecInside/TorBot",
        terms_url="https://github.com/DedSecInside/TorBot/blob/master/LICENSE",
        free_tier_status="Open Source (GPL-3.0) — Requires Tor daemon.",
        privacy_notes=(
            "Onion site discovery and metadata. No file downloads, no illegal content access, "
            "no credentials, no exploitation. Requires explicit opt-in and Tor network."
        ),
        limitations=(
            "Requires Tor daemon running. Experimental compatibility. "
            "Legal/jurisdictional compliance is operator's responsibility."
        ),
        enabled_by_default=False,
    )

    _REPO_PATH = "/Users/namansethi/Desktop/Osint_Gpt/tools/torbot"

    def is_installed(self) -> bool:
        """True when Tor binary is present and TorBot repo is cloned."""
        tor_present = shutil.which("tor") is not None
        repo_present = os.path.isdir(self._REPO_PATH)
        return tor_present and repo_present

    def get_version(self) -> str:
        if not self.is_installed():
            return "tor not found or repo not cloned"
        return f"torbot (repo: {self._REPO_PATH}) + tor daemon"

    def get_status(self) -> str:
        if not settings.TORBOT_ENABLED:
            return "disabled"
        return "available" if self.is_installed() else "not_configured"

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        if not settings.TORBOT_ENABLED:
            return [NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="torbot", category="url", input_type=indicator_type,
                input_hash=compute_sha256(indicator_value), status="disabled",
                observed_value=(
                    "TorBot is disabled. Set TORBOT_ENABLED=true in .env to enable. "
                    "Requires active Tor daemon (brew services start tor)."
                ),
                confidence_label="unverified", confidence_reason="Disabled by policy.",
                warnings=[
                    "TorBot accesses the Tor network. Operator is responsible for legal compliance.",
                    "No file downloads, no illegal content, no credentials, no exploitation.",
                ],
                identity_claim=False,
            )]
        if not self.is_installed():
            return [NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="torbot", category="url", input_type=indicator_type,
                input_hash=compute_sha256(indicator_value), status="not_configured",
                observed_value="TorBot repo or Tor daemon not found. Run: brew install tor && brew services start tor",
                confidence_label="unverified", confidence_reason="Not installed.",
                warnings=[], identity_claim=False,
            )]

        from app.local_tools.base import run_safe_subprocess
        import asyncio, json

        cmd = [
            "/Users/namansethi/Desktop/Osint_Gpt/.venv/bin/python3",
            os.path.join(self._REPO_PATH, "torbot.py"),
            "-u", indicator_value, "--json",
        ]
        stdout, stderr, rc = await run_safe_subprocess(cmd, timeout=90)
        observed = stdout.strip() if stdout.strip() else f"TorBot exited (rc={rc}). stderr: {stderr[:200]}"
        return [NormalizedFinding(
            investigation_id=investigation_id, indicator_id=indicator_id,
            provider="torbot", category="url", input_type=indicator_type,
            input_hash=compute_sha256(indicator_value),
            status="found" if rc == 0 and stdout.strip() else "empty",
            observed_value=observed[:2000],
            confidence_label="unverified",
            confidence_reason="Raw TorBot onion discovery output — not identity confirmation.",
            warnings=["TorBot accesses the Tor network. Operator is responsible for legal compliance."],
            identity_claim=False,
        )]

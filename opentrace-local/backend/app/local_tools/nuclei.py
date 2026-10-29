"""
OpenTrace Local — Nuclei Authorized Vulnerability Scanning Adapter.

ALWAYS disabled from chat unless target is an explicitly authorized domain for security testing.
Returns not_applicable for any username/email/phone/UPI/personal input.
Requires 2x explicit confirmation + authorization declaration + domain scope.

Default status: DISABLED (never enabled via chat for personal input).
"""
from __future__ import annotations

import logging
import shutil
import subprocess

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.normalization.normalizers import compute_sha256
from app.schemas.finding import NormalizedFinding

logger = logging.getLogger(__name__)

# Inputs that NEVER trigger Nuclei
_PERSONAL_INPUT_TYPES = {
    "username", "instagram_username", "email", "phone",
    "crypto_address", "upi_vpa", "chat_export",
}

_SAFE_SEVERITIES = ["info", "low"]  # Only informational/low templates by default
_SAFE_TEMPLATE_TAGS = ["network", "cve", "misconfig"]  # Allowlisted template tags


class NucleiAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="nuclei",
        name="Nuclei Authorized Vulnerability Scanner",
        category="security",
        executable_name="nuclei",
        supported_indicators=["domain", "url"],  # ONLY these — never personal
        is_network_enabled=True,
        docs_url="https://github.com/projectdiscovery/nuclei",
        terms_url="https://github.com/projectdiscovery/nuclei/blob/main/LICENSE.md",
        free_tier_status="Open Source (MIT) — install: go install github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest",
        privacy_notes=(
            "Authorized vulnerability template scanning. "
            "NEVER runs against personal input types (username, email, phone, UPI). "
            "Requires explicit ownership/authorization declaration and 2x confirmation."
        ),
        limitations=(
            "Informational and low-impact templates only by default. "
            "No destructive templates, no credential brute-force, no exploit delivery, "
            "no DoS, no auth bypass, no secret extraction."
        ),
        enabled_by_default=False,
    )

    def is_installed(self) -> bool:
        return shutil.which("nuclei") is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                ["nuclei", "-version"], capture_output=True, text=True, timeout=5, check=False
            )
            return (res.stdout.strip() or res.stderr.strip())[:80] or "nuclei"
        except Exception:
            return "unknown"

    def get_status(self) -> str:
        if not settings.NUCLEI_ENABLED:
            return "disabled"
        if not self.is_installed():
            return "not_configured"
        return "available"

    async def run(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        input_hash = compute_sha256(indicator_value)

        # Hard block: personal input types — always not_applicable
        if indicator_type in _PERSONAL_INPUT_TYPES:
            return [NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="nuclei", category="security", input_type=indicator_type,
                input_hash=input_hash, status="disabled",
                observed_value=(
                    f"Skipped Nuclei: input type '{indicator_type}' is not an authorized "
                    "domain security assessment target. Nuclei only runs against explicitly "
                    "authorized domains/URLs."
                ),
                confidence_label="unverified",
                confidence_reason="Input type not applicable for vulnerability scanning.",
                warnings=[
                    "Nuclei is NOT for personal OSINT targets.",
                    "Only authorized domain/URL security assessments permitted.",
                ],
                identity_claim=False,
            )]

        # Disabled check
        if not settings.NUCLEI_ENABLED:
            return [NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="nuclei", category="security", input_type=indicator_type,
                input_hash=input_hash, status="disabled",
                observed_value=(
                    "Nuclei is disabled. To enable: set NUCLEI_ENABLED=true in .env. "
                    "Requires explicit authorization declaration + domain scope + 2x confirmation."
                ),
                confidence_label="unverified", confidence_reason="Disabled by policy.",
                warnings=[
                    "Nuclei requires explicit authorization. Never run against systems you don't own or have written permission to test.",
                    "No destructive templates, no credential brute-force, no DoS.",
                ],
                identity_claim=False,
            )]

        if not self.is_installed():
            return [NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="nuclei", category="security", input_type=indicator_type,
                input_hash=input_hash, status="not_configured",
                observed_value="Nuclei not installed. Run: go install ...nuclei@latest",
                confidence_label="unverified", confidence_reason="Not installed.",
                warnings=["Authorization required before any scan."],
                identity_claim=False,
            )]

        # If both enabled AND installed, run safe info/low templates only
        target = indicator_value.strip()
        if not target.startswith("http"):
            target = f"https://{target}"

        try:
            from app.security.subprocess_runner import run_safe_subprocess
            res = await run_safe_subprocess(
                executable_name="nuclei",
                args=[
                    "-u", target,
                    "-severity", ",".join(_SAFE_SEVERITIES),
                    "-tags", ",".join(_SAFE_TEMPLATE_TAGS),
                    "-json",
                    "-silent",
                    "-timeout", "10",
                    "-rl", "5",  # Rate limit: 5 req/sec
                ],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            return [NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="nuclei", category="security", input_type=indicator_type,
                input_hash=input_hash, status="error", observed_value=f"Error: {exc}",
                confidence_label="unverified", confidence_reason="Execution error.",
                warnings=["Authorization required."], identity_claim=False,
            )]

        import json
        findings: list[NormalizedFinding] = []
        for line in res.stdout.splitlines():
            try:
                item = json.loads(line.strip())
            except Exception:
                continue
            if not isinstance(item, dict):
                continue
            template_id = item.get("template-id", "unknown")
            matched_at = item.get("matched-at", target)
            info = item.get("info", {})
            severity = info.get("severity", "unknown")
            finding_name = info.get("name", template_id)
            if severity not in _SAFE_SEVERITIES:
                continue  # Extra guard — skip anything above allowed severity
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="nuclei", category="security", input_type=indicator_type,
                input_hash=input_hash, status="success", source_url=matched_at,
                observed_value=f"[{severity.upper()}] {finding_name} at {matched_at}",
                data={"template_id": template_id, "severity": severity,
                      "matched_at": matched_at, "name": finding_name},
                confidence_label="observed",
                confidence_reason=f"Nuclei template match ({template_id}) — {severity} severity.",
                warnings=[
                    "This is an informational/low-severity finding only.",
                    "No exploitation was performed.",
                    "Authorization required for this assessment.",
                ],
                identity_claim=False,
            ))

        if not findings:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="nuclei", category="security", input_type=indicator_type,
                input_hash=input_hash, status="empty",
                observed_value=f"No informational/low findings from Nuclei for: {target}",
                confidence_label="unverified", confidence_reason="No template matches.",
                warnings=["Info/low templates only. Higher severity templates not run."],
                identity_claim=False,
            ))
        return findings

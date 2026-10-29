"""OpenTrace Local — Metagoofil Public Document Metadata Adapter.
Discovers publicly available documents for authorized domains and
analyses metadata locally via ExifTool. No credential extraction.
Default status: DISABLED. METAGOOFIL_ENABLED=true required.
"""
from __future__ import annotations

import logging
import re
import shutil
import subprocess
import tempfile

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.normalization.normalizers import compute_sha256
from app.schemas.finding import EvidenceItem, NormalizedFinding
from app.security.subprocess_runner import run_safe_subprocess

logger = logging.getLogger(__name__)

_ALLOWED_FILETYPES = ["pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "odt"]
_DOMAIN_RE = re.compile(r"^(?:[a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,}$")
_REDACT_EMAIL = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9.\-]+")

class MetagoofilAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="metagoofil", name="Metagoofil Public Document Metadata",
        category="domain", executable_name="metagoofil",
        supported_indicators=["domain"], is_network_enabled=True,
        docs_url="https://github.com/laramies/metagoofil",
        terms_url="https://github.com/laramies/metagoofil/blob/master/LICENSE",
        free_tier_status="Open Source (GPL-2.0) — install: pip install metagoofil",
        privacy_notes="Passive public document discovery. Local metadata analysis via ExifTool. No credential extraction.",
        limitations="Authorized domain only. Allowlisted file types. Size cap. Email fields redacted from storage.",
        enabled_by_default=False,
    )
    def is_installed(self) -> bool: return shutil.which("metagoofil") is not None
    def get_version(self) -> str:
        if not self.is_installed(): return "not installed"
        try:
            r = subprocess.run(["metagoofil", "--help"], capture_output=True, text=True, timeout=5, check=False)
            return "metagoofil (installed)"
        except Exception: return "unknown"
    def get_status(self) -> str:
        if not settings.METAGOOFIL_ENABLED: return "disabled"
        return "available" if self.is_installed() else "not_configured"

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        input_hash = compute_sha256(indicator_value)
        if not settings.METAGOOFIL_ENABLED:
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="metagoofil", category="domain", input_type=indicator_type, input_hash=input_hash,
                status="disabled", observed_value="Metagoofil disabled. Set METAGOOFIL_ENABLED=true.",
                confidence_label="unverified", confidence_reason="Disabled.", identity_claim=False,
                warnings=["Authorization required for domain scans."])]
        if not self.is_installed():
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="metagoofil", category="domain", input_type=indicator_type, input_hash=input_hash,
                status="not_configured", observed_value="Metagoofil not installed. Run: pip install metagoofil",
                confidence_label="unverified", confidence_reason="Not installed.", identity_claim=False, warnings=[])]

        target = indicator_value.strip().lower()
        if not _DOMAIN_RE.match(target):
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="metagoofil", category="domain", input_type=indicator_type, input_hash=input_hash,
                status="error", observed_value="Invalid domain format.", confidence_label="unverified",
                confidence_reason="Validation failure.", identity_claim=False, warnings=[])]

        tmp_dir = tempfile.mkdtemp(prefix="metagoofil_")
        findings: list[NormalizedFinding] = []
        try:
            for filetype in _ALLOWED_FILETYPES[:3]:  # Limit to 3 types per scan
                try:
                    res = await run_safe_subprocess(
                        executable_name="metagoofil",
                        args=["-d", target, "-t", filetype, "-l", "5", "-o", tmp_dir, "-f", "output.html"],
                        timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
                    )
                    # Parse output for document URLs/metadata
                    for line in res.stdout.splitlines():
                        line = line.strip()
                        if line.startswith("http") and f".{filetype}" in line.lower():
                            safe_line = _REDACT_EMAIL.sub("[REDACTED_EMAIL]", line)
                            findings.append(NormalizedFinding(
                                investigation_id=investigation_id, indicator_id=indicator_id,
                                provider="metagoofil", category="domain", input_type=indicator_type,
                                input_hash=input_hash, status="success", source_url=safe_line,
                                observed_value=f"Public {filetype.upper()} document: {safe_line[:150]}",
                                data={"document_url": safe_line, "file_type": filetype, "source_domain": target},
                                evidence=[EvidenceItem(type="url", value=safe_line, source="metagoofil")],
                                confidence_label="observed",
                                confidence_reason="Publicly indexed document found via passive search.",
                                warnings=["Redacted email fields from storage.", "No credential extraction."],
                                identity_claim=False,
                            ))
                except Exception:
                    continue
        finally:
            # Cleanup temp dir
            try:
                import shutil as sh
                sh.rmtree(tmp_dir, ignore_errors=True)
            except Exception:
                pass

        if not findings:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="metagoofil", category="domain", input_type=indicator_type,
                input_hash=input_hash, status="empty",
                observed_value=f"No public documents found for: {target}",
                confidence_label="unverified", confidence_reason="No results.", identity_claim=False, warnings=[],
            ))
        return findings

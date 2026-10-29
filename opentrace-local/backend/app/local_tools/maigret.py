"""
OpenTrace Local — Maigret Local Tool Adapter.

Performs public username presence checks and profile metadata parsing across public sites.
Strict constraints:
- One username per scan, zero wordlists.
- Fixed 30s timeout.
- Strict identity_claim=False on all findings.
- Captures duration and request metrics.
"""

from __future__ import annotations

import logging
import re
import shutil
import subprocess

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.normalization.normalizers import compute_sha256, normalize_username
from app.schemas.finding import EvidenceItem, NormalizedFinding
from app.security.subprocess_runner import run_safe_subprocess

logger = logging.getLogger(__name__)


class MaigretAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="maigret",
        name="Maigret Public Profile & Metadata Collector",
        category="username",
        executable_name="maigret",
        supported_indicators=["username"],
        is_network_enabled=True,  # Local-tools scan
        docs_url="https://github.com/soxoj/maigret",
        terms_url="https://github.com/soxoj/maigret/blob/main/LICENSE",
        free_tier_status="Open Source (GPL-3.0)",
        privacy_notes="Parses public page headers and public HTML tags only. Zero private account scraping or login bypass.",
        limitations="Profiles discovered via public page heuristics may be unverified, abandoned, or belonging to different individuals.",
        enabled_by_default=True,
    )

    def is_installed(self) -> bool:
        return shutil.which(self.metadata.executable_name) is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                [self.metadata.executable_name, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            return res.stdout.strip() or "maigret"
        except Exception:
            return "unknown"

    async def run(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        """Runs maigret for a single exact username."""
        clean_user = normalize_username(indicator_value)
        if not clean_user:
            return []

        # Execute maigret safely: maigret <username> --top-sites 50 --timeout 5 --print-found
        res = await run_safe_subprocess(
            executable_name="maigret",
            args=[clean_user, "--top-sites", "50", "--timeout", "5", "--print-found"],
            timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
        )

        findings: list[NormalizedFinding] = []

        # Parse lines: [+] Site: URL (status, etc.)
        url_pattern = re.compile(r"https?://[^\s<>\"']+")

        for line in res.stdout.splitlines():
            line_str = line.strip()
            if line_str.startswith("[+]"):
                urls = url_pattern.findall(line_str)
                if urls:
                    target_url = urls[0]
                    site_name = line_str.split(":")[0].replace("[+]", "").strip()

                    findings.append(
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="maigret",
                            category="username",
                            input_type=indicator_type,
                            input_hash=compute_sha256(clean_user),
                            status="success",
                            source_url=target_url,
                            observed_value=f"Public profile on {site_name}: {target_url}",
                            data={
                                "platform": site_name,
                                "profile_url": target_url,
                                "username": clean_user,
                                "scan_duration_seconds": res.duration_seconds,
                            },
                            evidence=[
                                EvidenceItem(
                                    type="url",
                                    value=target_url,
                                    source=f"maigret ({site_name})",
                                )
                            ],
                            confidence_label="possible_lead",
                            confidence_reason="Public web page match found by Maigret parser. Verification required.",
                            warnings=[
                                "Username correlation is technical and probabilistic; does not confirm physical identity.",
                            ],
                            identity_claim=False,
                        )
                    )

        if not findings:
            findings.append(
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="maigret",
                    category="username",
                    input_type=indicator_type,
                    input_hash=compute_sha256(clean_user),
                    status="empty",
                    observed_value=f"No public profile matches found for '{clean_user}'",
                    data={"username": clean_user, "scan_duration_seconds": res.duration_seconds},
                    confidence_label="unverified",
                    confidence_reason="No public accounts observed in searched top sites.",
                    warnings=["Handle may exist on private, unindexed, or unlisted platforms."],
                    identity_claim=False,
                )
            )

        return findings

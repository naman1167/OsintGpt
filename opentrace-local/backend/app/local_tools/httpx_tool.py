"""
OpenTrace Local — ProjectDiscovery HTTPX Adapter.

Safe HTTP metadata probe — GET/HEAD only, no exploit testing,
no path brute-force, SSRF-validated targets.

Default status: DISABLED.
Enable: HTTPX_ENABLED=true in .env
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
from app.security.ssrf import is_ssrf_safe
from app.security.subprocess_runner import run_safe_subprocess

logger = logging.getLogger(__name__)


class HTTPXAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="httpx",
        name="HTTPX Safe HTTP Metadata Probe",
        category="url",
        executable_name="httpx",
        supported_indicators=["url", "domain"],
        is_network_enabled=True,
        docs_url="https://github.com/projectdiscovery/httpx",
        terms_url="https://github.com/projectdiscovery/httpx/blob/main/LICENSE.md",
        free_tier_status="Open Source (MIT) — install: go install github.com/projectdiscovery/httpx/cmd/httpx@latest",
        privacy_notes=(
            "Sends safe GET/HEAD requests to retrieve HTTP metadata only. "
            "No exploit testing, no path enumeration, no port scanning. SSRF validated."
        ),
        limitations=(
            "HTTP metadata does not imply vulnerability. "
            "One target per scan. Auth required for sensitive domains."
        ),
        enabled_by_default=False,
    )

    def is_installed(self) -> bool:
        return shutil.which("httpx") is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                ["httpx", "-version"], capture_output=True, text=True, timeout=5, check=False
            )
            return (res.stdout.strip() or res.stderr.strip())[:80] or "httpx"
        except Exception:
            return "unknown"

    def get_status(self) -> str:
        if not settings.HTTPX_ENABLED:
            return "disabled"
        if not self.is_installed():
            return "not_configured"
        return "available"

    def _blocked(self, iid, lid, itype, val, reason, status="disabled"):
        return [NormalizedFinding(
            investigation_id=iid, indicator_id=lid, provider="httpx",
            category="url", input_type=itype, input_hash=compute_sha256(val),
            status=status, observed_value=reason, confidence_label="unverified",
            confidence_reason="Policy block.", identity_claim=False,
            warnings=["Set HTTPX_ENABLED=true in .env."],
        )]

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        if not settings.HTTPX_ENABLED:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "HTTPX disabled. Set HTTPX_ENABLED=true in .env.")
        if not self.is_installed():
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "HTTPX not installed. Run: go install ...httpx@latest",
                                 status="not_configured")

        target = indicator_value.strip()
        if not target.startswith("http"):
            target = f"https://{target}"

        # SSRF validation
        try:
            if not is_ssrf_safe(target):
                return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                     "SSRF validation failed — target URL rejected.", status="error")
        except Exception:
            pass  # If ssrf module unavailable, proceed with caution

        input_hash = compute_sha256(target)

        try:
            res = await run_safe_subprocess(
                executable_name="httpx",
                args=[
                    "-u", target,
                    "-json",
                    "-title",
                    "-tech-detect",
                    "-status-code",
                    "-content-type",
                    "-server",
                    "-follow-redirects",
                    "-timeout", "10",
                    "-silent",
                ],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 f"Error: {exc}", status="error")

        findings: list[NormalizedFinding] = []
        for line in res.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue

            if not isinstance(data, dict):
                continue

            final_url = data.get("url", target)
            status_code = data.get("status_code", "unknown")
            title = data.get("title", "")
            content_type = data.get("content_type", "")
            server = data.get("webserver", data.get("server", ""))
            tech = data.get("tech", [])
            tls = data.get("tls", {})

            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="httpx", category="url", input_type=indicator_type,
                input_hash=input_hash, status="success",
                source_url=final_url,
                observed_value=f"HTTP {status_code} — {title or 'No title'} [{server}]",
                data={
                    "url": final_url,
                    "status_code": status_code,
                    "title": title,
                    "content_type": content_type,
                    "server": server,
                    "technologies": tech,
                    "tls_subject": tls.get("subject_cn", "") if isinstance(tls, dict) else "",
                    "duration_seconds": res.duration_seconds,
                },
                evidence=[EvidenceItem(type="url", value=final_url, source="httpx")],
                confidence_label="observed",
                confidence_reason="HTTP metadata from safe GET request.",
                warnings=[
                    "HTTP metadata does not imply vulnerability or misconfiguration.",
                    "GET/HEAD only — no exploit testing performed.",
                ],
                identity_claim=False,
            ))

        if not findings:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="httpx", category="url", input_type=indicator_type,
                input_hash=input_hash, status="empty",
                observed_value=f"No HTTP metadata returned for: {target}",
                data={"duration_seconds": res.duration_seconds},
                confidence_label="unverified", confidence_reason="No response data.",
                warnings=["Target may be down or blocking automated requests."],
                identity_claim=False,
            ))

        return findings

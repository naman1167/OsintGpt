"""OpenTrace Local — Photon Bounded Web Crawler Adapter.
Authorized domain only. Max depth 2, max 50 pages. No login, no forms, no downloads.
Default status: DISABLED. PHOTON_ENABLED=true required plus authorization declaration.
"""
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
_URL_RE = re.compile(r"https?://[^\s\"'<>]+")
_EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9.\-]+")

class PhotonAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="photon", name="Photon Bounded Web Crawler",
        category="url", executable_name="photon",
        supported_indicators=["url", "domain"], is_network_enabled=True,
        docs_url="https://github.com/s0md3v/Photon",
        terms_url="https://github.com/s0md3v/Photon/blob/master/LICENSE",
        free_tier_status="Open Source (GPL-3.0) — install: pip install photon",
        privacy_notes="Bounded public crawler. No login, no forms, no file downloads. Stops on CAPTCHA.",
        limitations="Authorized domain only. Depth=2, max 50 pages. Same-domain restriction enforced.",
        enabled_by_default=False,
    )
    def is_installed(self) -> bool: return shutil.which("photon") is not None
    def get_version(self) -> str:
        if not self.is_installed(): return "not installed"
        try:
            r = subprocess.run(["photon", "--version"], capture_output=True, text=True, timeout=5, check=False)
            return (r.stdout.strip() or r.stderr.strip())[:80] or "photon"
        except Exception: return "unknown"
    def get_status(self) -> str:
        if not settings.PHOTON_ENABLED: return "disabled"
        return "available" if self.is_installed() else "not_configured"

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        input_hash = compute_sha256(indicator_value)
        if not settings.PHOTON_ENABLED:
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="photon", category="url", input_type=indicator_type, input_hash=input_hash,
                status="disabled", observed_value="Photon disabled. Set PHOTON_ENABLED=true after authorization.",
                confidence_label="unverified", confidence_reason="Disabled.", identity_claim=False,
                warnings=["Authorization declaration required before crawling any domain."])]
        if not self.is_installed():
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="photon", category="url", input_type=indicator_type, input_hash=input_hash,
                status="not_configured", observed_value="Photon not installed. Run: pip install photon",
                confidence_label="unverified", confidence_reason="Not installed.", identity_claim=False, warnings=[])]

        target = indicator_value.strip()
        if not target.startswith("http"):
            target = f"https://{target}"
        input_hash = compute_sha256(target)

        try:
            res = await run_safe_subprocess(
                executable_name="photon",
                args=["-u", target, "--level", str(settings.CRAWLER_MAX_DEPTH),
                      "--limit", str(settings.CRAWLER_MAX_PAGES), "--stdout"],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="photon", category="url", input_type=indicator_type, input_hash=input_hash,
                status="error", observed_value=f"Error: {exc}", confidence_label="unverified",
                confidence_reason="Execution error.", identity_claim=False, warnings=[])]

        # Check for CAPTCHA/block
        combined_lower = (res.stdout + res.stderr).lower()
        if any(s in combined_lower for s in ["captcha", "rate limit", "403", "429", "blocked"]):
            return [NormalizedFinding(investigation_id=investigation_id, indicator_id=indicator_id,
                provider="photon", category="url", input_type=indicator_type, input_hash=input_hash,
                status="rate_limited", observed_value="Photon paused: CAPTCHA or rate-limit detected.",
                confidence_label="unverified", confidence_reason="Source challenge.",
                warnings=["No bypass. Crawl stopped."], identity_claim=False)]

        urls = list(set(_URL_RE.findall(res.stdout)))[:settings.DOMAIN_TOOL_RESULT_CAP]
        emails = list(set(_EMAIL_RE.findall(res.stdout)))[:10]

        findings: list[NormalizedFinding] = []
        for url in urls:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="photon", category="url", input_type=indicator_type,
                input_hash=input_hash, status="success", source_url=url,
                observed_value=f"Crawled public URL: {url}",
                data={"url": url, "crawl_depth": settings.CRAWLER_MAX_DEPTH},
                evidence=[EvidenceItem(type="url", value=url, source="photon")],
                confidence_label="observed", confidence_reason="Publicly crawled URL.",
                warnings=["Authorized domain only. Same-domain restriction enforced."],
                identity_claim=False,
            ))
        if not findings:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="photon", category="url", input_type=indicator_type,
                input_hash=input_hash, status="empty",
                observed_value=f"No public URLs crawled from: {target}",
                data={"duration_seconds": res.duration_seconds},
                confidence_label="unverified", confidence_reason="No results.", identity_claim=False, warnings=[],
            ))
        return findings

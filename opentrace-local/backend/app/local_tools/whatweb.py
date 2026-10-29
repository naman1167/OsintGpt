"""
OpenTrace Local — WhatWeb Local Tool Adapter.

Website technology fingerprinting. Low-aggression, single-target only.
No exploit checks, no path brute-force, no aggressive plugins.

Default status: DISABLED.
Enable: WHATWEB_ENABLED=true in .env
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


class WhatWebAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="whatweb",
        name="WhatWeb Website Technology Fingerprinter",
        category="url",
        executable_name="whatweb",
        supported_indicators=["url", "domain"],
        is_network_enabled=True,
        docs_url="https://github.com/urbanadventurer/WhatWeb",
        terms_url="https://github.com/urbanadventurer/WhatWeb/blob/master/LICENSE",
        free_tier_status="Open Source (GPL-2.0) — install: gem install whatweb",
        privacy_notes=(
            "Sends a low-impact GET request to the target URL. No brute-force plugins, "
            "no exploit checks, no hidden path enumeration. Aggression level 1 only."
        ),
        limitations=(
            "Technology fingerprint is based on HTTP responses and page content. "
            "Results may be incomplete on JS-heavy SPAs. No security proof implied."
        ),
        enabled_by_default=False,
    )

    def is_installed(self) -> bool:
        return shutil.which("whatweb") is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                ["whatweb", "--version"], capture_output=True, text=True, timeout=5, check=False
            )
            return (res.stdout.strip() or res.stderr.strip())[:80] or "whatweb"
        except Exception:
            return "unknown"

    def get_status(self) -> str:
        if not settings.WHATWEB_ENABLED:
            return "disabled"
        if not self.is_installed():
            return "not_configured"
        return "available"

    def _blocked(self, investigation_id: str, indicator_id: str, indicator_type: str,
                 value: str, reason: str, status: str = "disabled") -> list[NormalizedFinding]:
        return [NormalizedFinding(
            investigation_id=investigation_id, indicator_id=indicator_id,
            provider="whatweb", category="url", input_type=indicator_type,
            input_hash=compute_sha256(value), status=status, observed_value=reason,
            confidence_label="unverified", confidence_reason="Tool blocked by policy.",
            warnings=["Set WHATWEB_ENABLED=true in .env."], identity_claim=False,
        )]

    async def run(self, investigation_id: str, indicator_id: str,
                  indicator_type: str, indicator_value: str) -> list[NormalizedFinding]:
        if not settings.WHATWEB_ENABLED:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "WhatWeb is disabled. Set WHATWEB_ENABLED=true in .env.")
        if not self.is_installed():
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 "WhatWeb not installed. Run: gem install whatweb",
                                 status="not_configured")

        target = indicator_value.strip()
        if not target.startswith("http"):
            target = f"https://{target}"

        input_hash = compute_sha256(target)

        try:
            res = await run_safe_subprocess(
                executable_name="whatweb",
                args=[target, "--log-json=-", "--aggression", "1", "--quiet"],
                timeout_seconds=settings.LOCAL_TOOL_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            return self._blocked(investigation_id, indicator_id, indicator_type, indicator_value,
                                 f"Execution error: {exc}", status="error")

        findings: list[NormalizedFinding] = []
        try:
            # WhatWeb JSON output is newline-delimited JSON objects
            for line in res.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue

                if not isinstance(data, list) or not data:
                    continue

                entry = data[0] if isinstance(data[0], dict) else {}
                target_url = entry.get("target", target)
                http_status = entry.get("http_status", "unknown")
                plugins = entry.get("plugins", {})

                techs: list[str] = []
                tech_data: dict = {}
                for plugin_name, plugin_val in plugins.items():
                    if isinstance(plugin_val, dict):
                        versions = plugin_val.get("version", [])
                        string_vals = plugin_val.get("string", [])
                        tech_entry = {"plugin": plugin_name}
                        if versions:
                            tech_entry["version"] = versions[0] if isinstance(versions, list) else versions
                        if string_vals:
                            tech_entry["string"] = string_vals[0] if isinstance(string_vals, list) else string_vals
                        techs.append(plugin_name)
                        tech_data[plugin_name] = tech_entry

                if techs:
                    findings.append(NormalizedFinding(
                        investigation_id=investigation_id, indicator_id=indicator_id,
                        provider="whatweb", category="url", input_type=indicator_type,
                        input_hash=input_hash, status="success",
                        source_url=target_url,
                        observed_value=f"Technologies detected: {', '.join(techs[:10])}",
                        data={
                            "target_url": target_url,
                            "http_status": http_status,
                            "technologies": tech_data,
                            "duration_seconds": res.duration_seconds,
                        },
                        evidence=[EvidenceItem(type="url", value=target_url, source="whatweb")],
                        confidence_label="observed",
                        confidence_reason="Technology fingerprint from HTTP response headers and page content.",
                        warnings=[
                            "Technology stack does not imply vulnerability.",
                            "Results based on low-aggression single GET request only.",
                        ],
                        identity_claim=False,
                    ))
        except Exception as exc:
            logger.warning("[WhatWeb] Parse error: %s", exc)

        if not findings:
            findings.append(NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="whatweb", category="url", input_type=indicator_type,
                input_hash=input_hash, status="empty",
                observed_value=f"No technology fingerprint returned for: {target}",
                data={"duration_seconds": res.duration_seconds},
                confidence_label="unverified",
                confidence_reason="No technology data extracted from response.",
                warnings=["Target may be down, using HSTS, or blocking automated requests."],
                identity_claim=False,
            ))

        return findings

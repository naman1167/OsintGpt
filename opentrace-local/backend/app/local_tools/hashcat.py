"""
OpenTrace Local — Hashcat Offline Hash Audit Adapter.

LOCAL ONLY. No network. User-owned hashes only.
Authorization + ownership declaration required.
Never returns plaintext to chat by default.
Absolutely prohibited uses documented below.

Default status: DISABLED.
Enable: HASHCAT_ENABLED=true in .env (for authorized CTF/lab/offline audit only).

PROHIBITED:
- Leaked password cracking
- Credentials from real people
- Account takeover / login attempts
- Credential stuffing
- Wordlists from victims
- Public target data
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
import shutil
import subprocess
import tempfile

from app.config import settings
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
from app.normalization.normalizers import compute_sha256
from app.schemas.finding import NormalizedFinding

logger = logging.getLogger(__name__)

_ALLOWED_HASH_ALGOS = {
    "0": "MD5", "100": "SHA1", "1400": "SHA256", "1700": "SHA512",
    "3200": "bcrypt", "500": "MD5crypt", "1800": "SHA512crypt",
}
_HASH_RE = re.compile(r"^[a-fA-F0-9$./]{32,}$")


class HashcatAdapter(BaseLocalTool):
    metadata = LocalToolMetadata(
        id="hashcat", name="Hashcat Offline Hash Auditor (Lab/CTF Only)",
        category="file_hash", executable_name="hashcat",
        supported_indicators=["file_hash"], is_network_enabled=False,
        docs_url="https://github.com/hashcat/hashcat",
        terms_url="https://github.com/hashcat/hashcat/blob/master/docs/license.txt",
        free_tier_status="Open Source (MIT) — install: brew install hashcat",
        privacy_notes=(
            "Offline only. No network access. User-owned hashes only. "
            "Authorization + ownership declaration required. "
            "Plaintext NOT returned to chat by default."
        ),
        limitations=(
            "PROHIBITED: leaked passwords, real people's credentials, account takeover, "
            "credential stuffing. Only authorized CTF/lab/offline audit use."
        ),
        enabled_by_default=False,
    )

    def is_installed(self) -> bool:
        return shutil.which("hashcat") is not None

    def get_version(self) -> str:
        if not self.is_installed():
            return "not installed"
        try:
            res = subprocess.run(
                ["hashcat", "--version"], capture_output=True, text=True, timeout=5, check=False
            )
            return (res.stdout.strip() or res.stderr.strip())[:80] or "hashcat"
        except Exception:
            return "unknown"

    def get_status(self) -> str:
        if not settings.HASHCAT_ENABLED:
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

        if not settings.HASHCAT_ENABLED:
            return [NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="hashcat", category="file_hash", input_type=indicator_type,
                input_hash=input_hash, status="disabled",
                observed_value=(
                    "Hashcat is disabled. Set HASHCAT_ENABLED=true for authorized offline CTF/lab use only. "
                    "PROHIBITED: real credentials, leaked passwords, account takeover."
                ),
                confidence_label="unverified", confidence_reason="Disabled by policy.",
                warnings=[
                    "PROHIBITED: leaked passwords, real people's credentials, credential stuffing.",
                    "PERMITTED: user-owned hashes, authorized CTF/lab, synthetic test data, offline only.",
                ],
                identity_claim=False,
            )]

        if not self.is_installed():
            return [NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="hashcat", category="file_hash", input_type=indicator_type,
                input_hash=input_hash, status="not_configured",
                observed_value="Hashcat not installed. Run: brew install hashcat",
                confidence_label="unverified", confidence_reason="Not installed.",
                warnings=["Authorized offline use only."], identity_claim=False,
            )]

        # Validate hash format
        clean_hash = indicator_value.strip()
        if not _HASH_RE.match(clean_hash):
            return [NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="hashcat", category="file_hash", input_type=indicator_type,
                input_hash=input_hash, status="error",
                observed_value="Invalid hash format.",
                confidence_label="unverified", confidence_reason="Validation failure.",
                warnings=["Only hex hashes accepted. Allowed algos: " + ", ".join(_ALLOWED_HASH_ALGOS.values())],
                identity_claim=False,
            )]

        # Run hashcat with benchmark/identify only — no actual cracking by default
        # (Cracking requires wordlist + explicit operator config outside this adapter)
        tmp_dir = tempfile.mkdtemp(prefix="hashcat_")
        try:
            hash_file = os.path.join(tmp_dir, "target.hash")
            with open(hash_file, "w") as f:
                f.write(clean_hash + "\n")

            proc = await asyncio.create_subprocess_exec(
                "hashcat", "--identify", hash_file,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                stdin=asyncio.subprocess.DEVNULL,
            )
            try:
                stdout_b, stderr_b = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=float(settings.HASHCAT_MAX_RUNTIME_SECONDS),
                )
            except TimeoutError:
                proc.kill()
                await proc.wait()
                return [NormalizedFinding(
                    investigation_id=investigation_id, indicator_id=indicator_id,
                    provider="hashcat", category="file_hash", input_type=indicator_type,
                    input_hash=input_hash, status="error",
                    observed_value="Hashcat timed out during hash identification.",
                    confidence_label="unverified", confidence_reason="Timeout.",
                    warnings=[], identity_claim=False,
                )]

            output = stdout_b.decode("utf-8", errors="replace") + stderr_b.decode("utf-8", errors="replace")
            detected_types: list[str] = []
            for line in output.splitlines():
                line = line.strip()
                for algo_name in _ALLOWED_HASH_ALGOS.values():
                    if algo_name.lower() in line.lower():
                        detected_types.append(algo_name)

            return [NormalizedFinding(
                investigation_id=investigation_id, indicator_id=indicator_id,
                provider="hashcat", category="file_hash", input_type=indicator_type,
                input_hash=input_hash, status="success",
                observed_value=f"Hash identification complete. Possible types: {', '.join(detected_types) or 'unknown'}",
                data={
                    "hash_type_candidates": detected_types,
                    "hash_value_sha256": input_hash,  # Never store raw hash in plaintext
                    "action": "identify_only",
                    "plaintext_returned": False,
                },
                confidence_label="observed",
                confidence_reason="Offline hash type identification via Hashcat --identify.",
                warnings=[
                    "Hash identification only — no cracking performed.",
                    "Plaintext NOT returned to chat.",
                    "Authorized offline use only. PROHIBITED: real credentials.",
                ],
                identity_claim=False,
            )]
        finally:
            try:
                import shutil as sh
                sh.rmtree(tmp_dir, ignore_errors=True)
            except Exception:
                pass

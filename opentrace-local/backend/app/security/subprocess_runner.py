"""
OpenTrace Local — Safe Async Subprocess Execution Engine.

Guarantees:
- Uses asyncio.create_subprocess_exec (strictly shell=False).
- Only executes strictly allowlisted local tool executables.
- Validates and sanitizes every argument (rejects control characters and newlines).
- Enforces strict execution timeouts and output buffer size limits.
- Returns structured JSON execution results and clean error mappings.
"""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import time
from dataclasses import dataclass

from app.config import settings

logger = logging.getLogger(__name__)

# Allowlisted executable names
ALLOWLISTED_BINARIES = {
    # Existing tools
    "exiftool", "sherlock", "maigret", "phoneinfoga", "social_mapper",
    # Identity tools
    "holehe",
    # Web / domain intelligence
    "theharvester", "dnstwist", "whatweb", "wappalyzer", "photon",
    # Passive asset discovery
    "amass", "subfinder", "httpx",
    # Extended intelligence
    "spiderfoot", "metagoofil",
    # High-risk / disabled by default
    "nuclei", "recon-ng", "reconng", "torbot", "hashcat",
}

# Prohibited control characters in arguments (newlines, null bytes, carriage returns)
_DANGEROUS_ARG_PATTERN = re.compile(r"[\r\n\x00-\x1f\x7f]")


class SubprocessSecurityError(Exception):
    """Raised when an argument or executable fails security validation."""


class SubprocessTimeoutError(Exception):
    """Raised when a tool execution exceeds the configured timeout."""


class SubprocessOutputLimitError(Exception):
    """Raised when tool output exceeds the maximum buffer limit."""


@dataclass
class SubprocessResult:
    command: str
    args: list[str]
    exit_code: int
    stdout: str
    stderr: str
    duration_seconds: float
    timed_out: bool = False
    output_truncated: bool = False


def sanitize_argument(arg: str) -> str:
    """Validates that an argument contains no control characters or shell injection bytes."""
    cleaned = str(arg).strip()
    if _DANGEROUS_ARG_PATTERN.search(cleaned):
        raise SubprocessSecurityError(
            f"Argument contains prohibited control or newline characters: {cleaned!r}"
        )
    return cleaned


async def run_safe_subprocess(
    executable_name: str,
    args: list[str],
    timeout_seconds: int = 30,
    max_output_bytes: int | None = None,
    cwd: str | None = None,
) -> SubprocessResult:
    """
    Executes an allowlisted binary asynchronously without shell invocation.
    """
    # 1. Allowlist verification
    base_exe = executable_name.strip().lower()
    if base_exe not in ALLOWLISTED_BINARIES:
        raise SubprocessSecurityError(
            f"Executable '{executable_name}' is not in the allowlist ({', '.join(ALLOWLISTED_BINARIES)})."
        )

    exe_path = shutil.which(base_exe)
    if not exe_path:
        raise SubprocessSecurityError(
            f"Allowlisted binary '{executable_name}' is not installed or not found in system PATH."
        )

    # 2. Argument validation & sanitization
    sanitized_args = [sanitize_argument(a) for a in args]
    max_bytes = max_output_bytes or settings.SUBPROCESS_MAX_OUTPUT_BYTES
    start_time = time.monotonic()

    # 3. Safe async subprocess invocation (shell=False)
    try:
        proc = await asyncio.create_subprocess_exec(
            exe_path,
            *sanitized_args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd,
        )

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(),
                timeout=float(timeout_seconds),
            )
        except TimeoutError:
            try:
                proc.kill()
                await proc.wait()
            except ProcessLookupError:
                pass
            duration = time.monotonic() - start_time
            raise SubprocessTimeoutError(
                f"Execution of '{executable_name}' timed out after {timeout_seconds} seconds."
            ) from None

        duration = time.monotonic() - start_time
        output_truncated = False

        if len(stdout_bytes) > max_bytes:
            stdout_bytes = stdout_bytes[:max_bytes]
            output_truncated = True

        if len(stderr_bytes) > max_bytes:
            stderr_bytes = stderr_bytes[:max_bytes]
            output_truncated = True

        stdout_str = stdout_bytes.decode("utf-8", errors="replace")
        stderr_str = stderr_bytes.decode("utf-8", errors="replace")

        return SubprocessResult(
            command=executable_name,
            args=sanitized_args,
            exit_code=proc.returncode if proc.returncode is not None else -1,
            stdout=stdout_str,
            stderr=stderr_str,
            duration_seconds=round(duration, 3),
            timed_out=False,
            output_truncated=output_truncated,
        )

    except Exception as exc:
        if isinstance(exc, (SubprocessSecurityError, SubprocessTimeoutError)):
            raise
        raise SubprocessSecurityError(f"Subprocess execution failed: {exc}") from exc

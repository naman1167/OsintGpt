"""
OpenTrace Local — SoIG Compatibility Assessment Module.

SoIG (https://github.com/yezz123/SoIG) is an older Python CLI for
Instagram public OSINT. This module inspects a local clone of the
repository to determine whether it is safe to use.

Assessment logic:
1. Checks whether the repo is cloned at SOIG_REPO_PATH.
2. Inspects requirements.txt for known private-API libraries.
3. Checks Python version compatibility.
4. Reports a structured compatibility assessment.

This module is READ-ONLY. It does not execute any SoIG code.
"""

from __future__ import annotations

import os
import sys

# Libraries that indicate use of private/login-required Instagram API
_PRIVATE_API_INDICATORS = frozenset({
    "instagrapi",       # Uses private Instagram API (requires login)
    "instagram-private-api",
    "instagram_private_api",
    "instagramy",       # May use private endpoints
    "pyspark",          # Unrelated but would be suspicious
    "instagram-scraper", # Older scraper tool
})

# Libraries that are acceptable (public web scraping or standard HTTP)
_ACCEPTABLE_LIBRARIES = frozenset({
    "requests",
    "httpx",
    "aiohttp",
    "bs4",
    "beautifulsoup4",
    "lxml",
    "html.parser",
    "json",
    "re",
    "instaloader",  # Can use public mode (--no-login)
})

# Marker that could indicate authenticated session use in requirements
_SESSION_MARKERS = frozenset({
    "session",
    "cookie",
    "login",
    "auth",
    "credential",
    "password",
    "token",
})


class SoIGCompatibilityReport:
    """Structured report of SoIG compatibility for OpenTrace Local integration."""

    def __init__(
        self,
        available: bool,
        repo_path: str | None,
        python_compatible: bool,
        uses_public_methods_only: bool | None,
        requires_login: bool | None,
        requires_api_key: bool,
        terms_status: str,
        enabled_by_default: bool,
        reason: str,
        detected_libraries: list[str],
        private_api_detected: list[str],
    ) -> None:
        self.available = available
        self.repo_path = repo_path
        self.python_compatible = python_compatible
        self.uses_public_methods_only = uses_public_methods_only
        self.requires_login = requires_login
        self.requires_api_key = requires_api_key
        self.terms_status = terms_status
        self.enabled_by_default = enabled_by_default
        self.reason = reason
        self.detected_libraries = detected_libraries
        self.private_api_detected = private_api_detected

    def to_dict(self) -> dict:
        return {
            "available": self.available,
            "repo_path": self.repo_path,
            "python_compatible": self.python_compatible,
            "uses_public_methods_only": self.uses_public_methods_only,
            "requires_login": self.requires_login,
            "requires_api_key": self.requires_api_key,
            "terms_status": self.terms_status,
            "enabled_by_default": self.enabled_by_default,
            "reason": self.reason,
            "detected_libraries": self.detected_libraries,
            "private_api_detected": self.private_api_detected,
        }

    def is_safe_to_run(self) -> bool:
        """Returns True only if no private-API libraries and login not required."""
        return (
            self.available
            and self.python_compatible
            and not self.requires_login
            and len(self.private_api_detected) == 0
            and self.uses_public_methods_only is True
        )


def _find_entry_point(repo_path: str) -> str | None:
    """Finds the main entry point of the SoIG repository."""
    candidates = ["main.py", "soig.py", "soig/main.py", "run.py", "cli.py", "app.py"]
    for name in candidates:
        full = os.path.join(repo_path, name)
        if os.path.isfile(full):
            return full
    # Check if there's a package directory
    for entry in os.listdir(repo_path):
        init = os.path.join(repo_path, entry, "__main__.py")
        if os.path.isfile(init):
            return init
    return None


def _parse_requirements(req_path: str) -> tuple[list[str], list[str]]:
    """
    Parses a requirements.txt file.
    Returns (all_libs, private_api_libs).
    """
    all_libs: list[str] = []
    private_libs: list[str] = []

    if not os.path.isfile(req_path):
        return all_libs, private_libs

    try:
        with open(req_path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                # Extract package name (before version specifiers)
                pkg_name = line.split("==")[0].split(">=")[0].split("<=")[0].split(">")[0].split("<")[0].split("[")[0].strip().lower()
                if pkg_name:
                    all_libs.append(pkg_name)
                    if pkg_name in _PRIVATE_API_INDICATORS:
                        private_libs.append(pkg_name)
    except OSError:
        pass

    return all_libs, private_libs


def _scan_source_for_login_patterns(repo_path: str) -> bool:
    """
    Scans Python source files for login/session/credential patterns.
    Returns True if login-related patterns are found.
    """
    patterns = [
        "login(", "session.login", "authenticate(", "get_session(",
        "cookie_jar", "session_cookie", ".login_user(", "login_flow",
        "challengelogin", "two_factor", "2fa",
    ]
    for root, _dirs, files in os.walk(repo_path):
        # Skip hidden dirs and __pycache__
        if any(part.startswith(".") or part == "__pycache__" for part in root.split(os.sep)):
            continue
        for fname in files:
            if not fname.endswith(".py"):
                continue
            fpath = os.path.join(root, fname)
            try:
                with open(fpath, encoding="utf-8", errors="ignore") as f:
                    content = f.read().lower()
                    if any(pat in content for pat in patterns):
                        return True
            except OSError:
                continue
    return False


def assess_soig_compatibility(repo_path: str | None) -> SoIGCompatibilityReport:
    """
    Performs a full compatibility assessment for a SoIG repository clone.
    Read-only inspection — never executes any SoIG code.
    """
    if not repo_path:
        return SoIGCompatibilityReport(
            available=False,
            repo_path=None,
            python_compatible=True,
            uses_public_methods_only=None,
            requires_login=None,
            requires_api_key=False,
            terms_status="unknown",
            enabled_by_default=False,
            reason="SOIG_REPO_PATH environment variable is not set. Clone the repository first.",
            detected_libraries=[],
            private_api_detected=[],
        )

    if not os.path.isdir(repo_path):
        return SoIGCompatibilityReport(
            available=False,
            repo_path=repo_path,
            python_compatible=True,
            uses_public_methods_only=None,
            requires_login=None,
            requires_api_key=False,
            terms_status="unknown",
            enabled_by_default=False,
            reason=f"Repository directory not found at: {repo_path}",
            detected_libraries=[],
            private_api_detected=[],
        )

    # Check entry point exists
    entry_point = _find_entry_point(repo_path)
    if not entry_point:
        return SoIGCompatibilityReport(
            available=False,
            repo_path=repo_path,
            python_compatible=True,
            uses_public_methods_only=None,
            requires_login=None,
            requires_api_key=False,
            terms_status="unknown",
            enabled_by_default=False,
            reason=(
                "Repository cloned but no recognizable entry point found "
                "(main.py, soig.py, etc.). The repository structure may have changed."
            ),
            detected_libraries=[],
            private_api_detected=[],
        )

    # Python version check
    py_version = sys.version_info
    python_compatible = py_version >= (3, 8)

    # Requirements inspection
    req_candidates = [
        os.path.join(repo_path, "requirements.txt"),
        os.path.join(repo_path, "requirements", "base.txt"),
    ]
    all_libs: list[str] = []
    private_libs: list[str] = []
    for req_path in req_candidates:
        found_libs, found_private = _parse_requirements(req_path)
        all_libs.extend(found_libs)
        private_libs.extend(found_private)

    all_libs = list(set(all_libs))
    private_libs = list(set(private_libs))

    # Source code scan for login/session patterns
    login_detected = _scan_source_for_login_patterns(repo_path)

    # instaloader can work in public mode — flag it as a warning but not a block
    uses_instaloader = "instaloader" in all_libs

    # Determine overall safety
    uses_public_only: bool | None = None
    requires_login: bool | None = None

    if private_libs:
        uses_public_only = False
        requires_login = True
        terms_status = "restricted"
        reason = (
            f"BLOCKED: Private Instagram API libraries detected in requirements: "
            f"{', '.join(private_libs)}. These libraries require Instagram login/session "
            f"and are not permitted in OpenTrace Local."
        )
    elif login_detected:
        uses_public_only = False
        requires_login = True
        terms_status = "restricted"
        reason = (
            "BLOCKED: Login/session/authentication patterns detected in source code. "
            "SoIG may require Instagram login to function. "
            "Manual review required before enabling."
        )
    elif uses_instaloader:
        # instaloader can work without login for public profiles
        uses_public_only = None  # Uncertain — depends on usage
        requires_login = None
        terms_status = "unknown"
        reason = (
            "CAUTION: instaloader detected. It CAN be used in public-only mode (--no-login) "
            "but may also be configured to use session cookies. "
            "Manual source review required to confirm public-only usage."
        )
    else:
        # No private API or login patterns detected
        uses_public_only = True
        requires_login = False
        terms_status = "reviewed"
        reason = (
            "No private Instagram API libraries or login patterns detected in source code. "
            "Tool appears to use public web access only. "
            "Still disabled by default — set SOIG_ENABLED=true after your own review."
        )

    return SoIGCompatibilityReport(
        available=entry_point is not None,
        repo_path=repo_path,
        python_compatible=python_compatible,
        uses_public_methods_only=uses_public_only,
        requires_login=requires_login,
        requires_api_key=False,
        terms_status=terms_status,
        enabled_by_default=False,  # ALWAYS false regardless of assessment
        reason=reason,
        detected_libraries=all_libs,
        private_api_detected=private_libs,
    )


# Module-level singleton for use in adapter
def get_compatibility_report() -> SoIGCompatibilityReport:
    """Returns a fresh compatibility report based on current settings."""
    from app.config import settings
    return assess_soig_compatibility(settings.SOIG_REPO_PATH)

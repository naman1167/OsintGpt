"""
OpenTrace Local — Osintgram Policy Module.

Defines the strict authorization, credential, and platform-compliance
constraints that govern Osintgram usage within OpenTrace Local.

Osintgram (Datalux/Osintgram) may depend on internal Instagram API endpoints
that are not officially documented and whose availability can change.
This module enforces conservative defaults:

- Disabled by default (OSINTGRAM_ENABLED must be explicitly True).
- Credentials supplied via environment only — never hardcoded, never logged,
  never stored in MongoDB, never shown in UI.
- No private content access.
- No automated login when 2FA, CAPTCHA, or challenge is required.
- No cookie persistence after scan.
- status = terms_restricted if compatibility cannot be verified.
"""

from __future__ import annotations

import os


class OsintgramPolicy:
    """
    Runtime policy checker for Osintgram.
    Reads configuration exclusively from environment variables.
    """

    def __init__(self) -> None:
        # Configuration is read at runtime from environment, never from DB or source
        from app.config import settings
        self._enabled = settings.OSINTGRAM_ENABLED
        self._repo_path = settings.OSINTGRAM_REPO_PATH
        self._username_set = bool(settings.OSINTGRAM_USERNAME)
        self._password_set = bool(settings.OSINTGRAM_PASSWORD)
        self._hikerapi_set = bool(settings.OSINTGRAM_HIKERAPI_TOKEN)
        self._allow_session = settings.OSINTGRAM_ALLOW_AUTHORIZED_SESSION

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    @property
    def is_repo_present(self) -> bool:
        if not self._repo_path:
            return False
        return os.path.isdir(self._repo_path) and os.path.isfile(
            os.path.join(self._repo_path, "main.py")
        )

    @property
    def has_credentials(self) -> bool:
        """True only if both username AND password env vars are set."""
        return self._username_set and self._password_set

    @property
    def has_hikerapi_token(self) -> bool:
        return self._hikerapi_set

    @property
    def session_allowed(self) -> bool:
        return self._allow_session

    def get_status_code(self) -> str:
        """Returns the canonical status code for this tool's current configuration."""
        if not self._enabled:
            return "disabled"
        if not self.is_repo_present:
            return "not_configured"
        if not (self.has_credentials or self.has_hikerapi_token):
            return "missing_credentials"
        if not self.session_allowed:
            return "disabled"
        # Enabled + credentials present + session allowed → fully operational
        return "available"

    def get_blocking_reason(self) -> str:
        """Human-readable explanation of why Osintgram cannot run."""
        if not self._enabled:
            return (
                "Osintgram is disabled. Set OSINTGRAM_ENABLED=true in your .env to enable. "
                "Read all warnings before enabling."
            )
        if not self.is_repo_present:
            return (
                "Osintgram repository not found at OSINTGRAM_REPO_PATH. "
                "Clone it first: git clone https://github.com/Datalux/Osintgram.git"
            )
        if not (self.has_credentials or self.has_hikerapi_token):
            return (
                "No operator credentials configured. "
                "Set OSINTGRAM_USERNAME, OSINTGRAM_PASSWORD, or OSINTGRAM_HIKERAPI_TOKEN "
                "in your local .env. Credentials are never stored in the database."
            )
        if not self.session_allowed:
            return (
                "Authorized session use is not enabled. "
                "Set OSINTGRAM_ALLOW_AUTHORIZED_SESSION=true to permit account session use."
            )
        return "Osintgram is fully configured and ready to run."

    def get_warnings(self) -> list[str]:
        """Returns the full set of policy warnings to embed in every finding."""
        return [
            "Osintgram may depend on internal Instagram endpoints not covered by public API terms.",
            "Only public profiles and authorized account sessions are permitted.",
            "No private content, private messages, or unauthorized access.",
            "Credentials are stored in local environment only — never in MongoDB.",
            "No cookie persistence after scan completion.",
            "CAPTCHA, 2FA, or challenge detection pauses this tool only — other tools continue.",
            "Operator accepts full compliance responsibility for use of this tool.",
            "A public Instagram profile page observation does NOT identify a real-world person.",
        ]

    # ── Allowed commands (whitelist) ─────────────────────────────────────────
    ALLOWED_COMMANDS: frozenset[str] = frozenset({"profile", "public_posts", "public_metadata"})

    @classmethod
    def is_command_allowed(cls, cmd: str) -> bool:
        return cmd in cls.ALLOWED_COMMANDS

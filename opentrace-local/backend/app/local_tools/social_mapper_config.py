"""
OpenTrace Local — Social Mapper Configuration.

Runtime dependency and configuration check for the Social Mapper tool.
Social Mapper is an old Python repository (Greenwolf/social_mapper) that requires
Firefox, Geckodriver, and Selenium.

Credentials are NEVER stored by this module. The tool requires manual operator
login in a visible browser session; it does not automate credential entry.
"""

from __future__ import annotations

import os
import shutil
import subprocess


class SocialMapperConfig:
    """Runtime configuration and dependency checker for Social Mapper."""

    def __init__(self, repo_path: str | None = None) -> None:
        self.repo_path = repo_path

    @property
    def repo_present(self) -> bool:
        """Checks if the social_mapper repository has been cloned."""
        if not self.repo_path:
            return False
        return os.path.isdir(self.repo_path) and os.path.isfile(
            os.path.join(self.repo_path, "social_mapper.py")
        )

    @property
    def python_version(self) -> str:
        """Returns the Python version available in PATH."""
        try:
            res = subprocess.run(
                ["python3", "--version"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            return res.stdout.strip() or res.stderr.strip()
        except Exception:
            return "unknown"

    @property
    def firefox_present(self) -> bool:
        """Checks if Firefox binary is in PATH."""
        return shutil.which("firefox") is not None

    @property
    def geckodriver_present(self) -> bool:
        """Checks if geckodriver binary is in PATH."""
        return shutil.which("geckodriver") is not None

    @property
    def selenium_installed(self) -> bool:
        """Checks if selenium Python package is importable."""
        try:
            import importlib
            spec = importlib.util.find_spec("selenium")
            return spec is not None
        except Exception:
            return False

    def get_missing_dependencies(self) -> list[str]:
        """Returns a list of unmet dependency names."""
        missing = []
        if not self.repo_present:
            missing.append("social_mapper repository (SOCIAL_MAPPER_REPO_PATH not set or missing)")
        if not self.selenium_installed:
            missing.append("selenium Python package")
        # geckodriver + firefox are optional warnings — username-only mode can work without them
        return missing

    def is_fully_configured(self) -> bool:
        """Returns True if core dependencies are met (repo + selenium)."""
        return len(self.get_missing_dependencies()) == 0

    def status_summary(self) -> dict[str, str | bool]:
        return {
            "repo_present": self.repo_present,
            "repo_path": self.repo_path or "(not set)",
            "python_version": self.python_version,
            "firefox_present": self.firefox_present,
            "geckodriver_present": self.geckodriver_present,
            "selenium_installed": self.selenium_installed,
            "fully_configured": self.is_fully_configured(),
            "missing": ", ".join(self.get_missing_dependencies()) or "none",
        }

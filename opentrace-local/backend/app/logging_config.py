"""
OpenTrace Local — Logging Configuration with Secret Redaction.

Ensures API keys, tokens, and sensitive authorization headers are never logged.
"""

from __future__ import annotations

import logging
import re
import sys

from app.config import settings

# Sensitive parameter patterns to redact
_SENSITIVE_PATTERNS = [
    re.compile(
        r"(api[_-]?key|token|password|secret|authorization|auth_token)=([^\s&]+)", re.IGNORECASE
    ),
    re.compile(r"(Bearer\s+)[a-zA-Z0-9_\-\.]+", re.IGNORECASE),
]


class SecretRedactionFilter(logging.Filter):
    """Filters log records to strip credentials and API keys."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {k: self._redact(str(v)) for k, v in record.args.items()}
            elif isinstance(record.args, tuple):
                record.args = tuple(self._redact(str(arg)) for arg in record.args)
        return True

    @staticmethod
    def _redact(text: str) -> str:
        # Redact specific configured secrets if present
        for key in (
            settings.VIRUSTOTAL_API_KEY,
            settings.URLSCAN_API_KEY,
            settings.LOCAL_ADMIN_TOKEN,
        ):
            if key and len(key) > 4:
                text = text.replace(key, "[REDACTED_SECRET]")

        # Redact pattern matches
        for pat in _SENSITIVE_PATTERNS:
            text = pat.sub(r"\1=[REDACTED]", text)
        return text


def setup_logging() -> None:
    """Configures structured logging for OpenTrace Local."""
    log_level = logging.DEBUG if settings.DEBUG else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(log_level)
    handler.addFilter(SecretRedactionFilter())

    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s]: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers = [handler]

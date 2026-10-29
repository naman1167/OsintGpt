import logging
import re

from app.config import settings


def mask_phone_number(phone_str: str) -> str:
    """
    Masks digits of a phone number while retaining the country prefix and last two digits.
    Example: '+16502530000' -> '+1******00'
             '+919876543210' -> '+91********10'
    """
    cleaned = phone_str.strip()
    if not cleaned:
        return ""

    has_plus = cleaned.startswith("+")
    digits = "".join(c for c in cleaned if c.isdigit())

    if len(digits) <= 4:
        return "****"

    # Identify prefix length (e.g. 1 digit for US, 2 for India/UK, etc.)
    prefix_len = 1 if (has_plus and digits.startswith("1")) else (2 if len(digits) >= 10 else 1)
    prefix = digits[:prefix_len]
    suffix = digits[-2:]
    masked_middle = "*" * (len(digits) - prefix_len - 2)

    return f"+{prefix}{masked_middle}{suffix}" if has_plus else f"{prefix}{masked_middle}{suffix}"


SECRETS_TO_REDACT: list[str] = []


def _get_secrets_to_redact() -> list[str]:
    """
    Collects all configured API keys/tokens from settings and custom registrations.
    """
    secrets: list[str] = list(SECRETS_TO_REDACT)
    for key_attr in [
        "GEMINI_API_KEY",
        "GEMINI_KEY_PHONE",
        "GEMINI_KEY_SOCIAL",
        "GEMINI_KEY_ORCHESTRATOR",
        "GEMINI_KEY_CHAT",
        "GOOGLE_CSE_API_KEY",
        "BING_SEARCH_API_KEY",
        "HIBP_API_KEY",
        "IPQUERY_API_KEY",
        "HUNTER_API_KEY",
        "ABSTRACT_PHONE_API_KEY",
        "NUMVERIFY_API_KEY",
        "NUMLOOKUP_API_KEY",
        "VERIPHONE_API_KEY",
    ]:
        val = getattr(settings, key_attr, None)
        if val and isinstance(val, str) and len(val.strip()) > 3:
            secrets.append(val.strip())

    # Redact keys from GEMINI_API_KEYS pool if provided
    pool_str = getattr(settings, "GEMINI_API_KEYS", None)
    if pool_str and isinstance(pool_str, str):
        for part in pool_str.split(","):
            part_clean = part.strip()
            if len(part_clean) > 3:
                secrets.append(part_clean)
    return secrets


# Regex pattern to match international phone numbers in log messages
PHONE_LOG_PATTERN = re.compile(r"(\+?\d{1,4}[-.\s]?\(?\d{1,4}\)?[-.\s]?\d{1,4}[-.\s]?\d{2,9})")


class SecretRedactingFormatter(logging.Formatter):
    """
    Formatter that redacts sensitive API keys and masks phone numbers from log outputs.
    """

    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)

        # 1. Redact API keys
        for secret in _get_secrets_to_redact():
            if secret in message:
                message = message.replace(secret, "[REDACTED]")

        # 2. Mask phone numbers in log lines
        def _mask_match(match: re.Match[str]) -> str:
            val = match.group(0)
            digits = "".join(c for c in val if c.isdigit())
            # Only mask if it looks like a full phone number (>= 7 digits)
            if len(digits) >= 7:
                return mask_phone_number(val)
            return val

        message = PHONE_LOG_PATTERN.sub(_mask_match, message)
        return message


def setup_logger() -> logging.Logger:
    logger = logging.getLogger("fraudtrace")
    logger.setLevel(logging.INFO)

    # Add handler if none exists
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setLevel(logging.INFO)
        formatter = SecretRedactingFormatter(
            "[%(asctime)s] %(levelname)s in %(module)s: %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


logger = setup_logger()

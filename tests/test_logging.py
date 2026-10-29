import logging
from io import StringIO

from app.core.secure_logging import SECRETS_TO_REDACT, SecretRedactingFormatter


def test_secret_redaction() -> None:
    # Add temporary test secret to redact
    test_secret = "super_secret_api_key_xyz_123"
    SECRETS_TO_REDACT.append(test_secret)

    log_capture = StringIO()
    handler = logging.StreamHandler(log_capture)
    formatter = SecretRedactingFormatter("%(message)s")
    handler.setFormatter(formatter)

    test_logger = logging.getLogger("test_redact")
    test_logger.setLevel(logging.INFO)
    test_logger.addHandler(handler)

    # Log a sensitive statement
    test_logger.info(f"Connecting with API Key: {test_secret}")

    # Verify stdout does not contain the raw key but has the redaction label
    output = log_capture.getvalue().strip()
    assert test_secret not in output
    assert "[REDACTED]" in output

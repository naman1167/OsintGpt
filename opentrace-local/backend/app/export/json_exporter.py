"""
OpenTrace Local — JSON & Structured Export Engine.
"""

from __future__ import annotations

import datetime
from typing import Any

from app.schemas.finding import NormalizedFinding


def generate_json_export(
    investigation: dict[str, Any],
    indicators: list[dict[str, Any]],
    findings: list[NormalizedFinding],
) -> dict[str, Any]:
    """Generates a complete JSON evidence package."""
    return {
        "app": "OpenTrace Local",
        "version": "0.1.0",
        "export_timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        "investigation": investigation,
        "indicators": indicators,
        "findings": [f.model_dump() for f in findings],
        "disclaimer": (
            "This export contains technical leads collected from public data and local file inspection. "
            "It does not constitute physical or legal identity confirmation (identity_claim=False)."
        ),
    }

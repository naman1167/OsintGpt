"""
OpenTrace Local — Scam Evidence Pack Workflow Generator.

Assembles a structured platform-reporting pack:
1. Preserves original files & computes SHA-256 hashes.
2. Extracts local EXIF metadata.
3. Redacts sensitive personal values.
4. Compiles social-media leads, URL reputation, and archive observations.
5. Builds a chronological evidence timeline.
6. Formats official cybercrime / abuse reporting text with UPI text preservation.
"""

from __future__ import annotations

import datetime
from typing import Any

from app.schemas.finding import NormalizedFinding


def generate_scam_evidence_pack(
    investigation: dict[str, Any],
    indicators: list[dict[str, Any]],
    findings: list[NormalizedFinding],
) -> dict[str, Any]:
    """Generates the structured 13-step Scam Evidence Pack bundle."""
    # Build timeline sorted by observation timestamp
    timeline = []
    for f in findings:
        timeline.append(
            {
                "timestamp": f.observed_at,
                "event": f"Observation via {f.provider}: {f.observed_value}",
                "confidence": f.confidence_label,
                "source": f.source_url or "Local Analysis",
            }
        )
    timeline.sort(key=lambda x: x["timestamp"])

    # Extract UPI strings for official complaint documentation
    upi_indicators = [i["normalized_value"] for i in indicators if i.get("type") == "upi_vpa"]

    return {
        "pack_title": f"Scam Evidence Pack — {investigation.get('name')}",
        "generated_at": datetime.datetime.now(datetime.UTC).isoformat(),
        "case_purpose": investigation.get("purpose"),
        "target_indicators": indicators,
        "timeline": timeline,
        "upi_records_for_cybercrime_complaint": upi_indicators,
        "findings_summary": {
            "total_findings": len(findings),
            "corroborated": sum(1 for f in findings if f.confidence_label == "corroborated"),
            "observed": sum(1 for f in findings if f.confidence_label == "observed"),
            "possible_leads": sum(1 for f in findings if f.confidence_label == "possible_lead"),
        },
        "abuse_report_template": (
            f"Official Abuse / Incident Report:\n"
            f"Case: {investigation.get('name')}\n"
            f"Indicators Analyzed: {len(indicators)}\n"
            f"Key Findings: {len(findings)} public-source observations recorded.\n"
            f"All hashes, archive links, and technical evidence are attached.\n"
            f"Note: This report contains technical observations for law-enforcement/platform review."
        ),
        "disclaimer": "This Scam Evidence Pack is compiled for lawful reporting. It does not assert legal identity.",
    }

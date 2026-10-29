"""
Dork parser for converting raw text, markdown blocks, and lists into typed DorkTemplates.
"""

from __future__ import annotations

import re

from app.dorks.dork_classifier import classify_dork_template
from app.dorks.dork_safety import extract_placeholders
from app.dorks.models import DorkTemplate
from app.dorks.provenance import generate_dork_id


def parse_dork_line(
    raw_line: str,
    source_id: str = "",
    source_url: str = "",
    source_revision: str = "main",
    engine: str = "google",
) -> DorkTemplate | None:
    """
    Parses a single line into a DorkTemplate with automatic placeholder detection and classification.
    """
    line = raw_line.strip()
    if not line or line.startswith("#") or line.startswith("//"):
        return None

    # Strip bullet markdown prefixes
    line = re.sub(r"^[-*+]\s+", "", line).strip()
    # Strip backticks
    line = re.sub(r"^`|`$", "", line).strip()

    if not line:
        return None

    # Check if there is an embedded description like `dork text - description`
    description = ""
    if " - " in line:
        parts = line.split(" - ", 1)
        template_str = parts[0].strip()
        description = parts[1].strip()
    elif " # " in line:
        parts = line.split(" # ", 1)
        template_str = parts[0].strip()
        description = parts[1].strip()
    else:
        template_str = line

    placeholders = extract_placeholders(template_str)

    # Classify template
    classification = classify_dork_template(template_str, description)

    # Determine allowed target types
    target_types: list[str] = []
    for ph in placeholders:
        t = ph.strip("{}")
        if t in ("username", "display_name", "domain", "url", "public_url", "organization"):
            target_types.append(t)

    dork_id = generate_dork_id(template_str, engine)

    return DorkTemplate(
        dork_id=dork_id,
        source_id=source_id,
        category=classification.category,
        engine=engine,
        template=template_str,
        placeholders=placeholders,
        description=description or f"Public search template for {classification.category}",
        intended_use=f"Public OSINT investigation of {classification.category}",
        risk_level=classification.risk_level,
        safety_status=classification.safety_status,
        allowed_target_types=target_types or ["username", "domain"],
        requires_authorization=(classification.safety_status != "safe"),
        requires_confirmation=False,
        external_destination="Public Search Engine Index",
        source_url=source_url,
        source_revision=source_revision,
        enabled=classification.safe_to_execute,
    )


def parse_dork_collection(
    content: str,
    source_id: str = "",
    source_url: str = "",
    source_revision: str = "main",
    engine: str = "google",
) -> list[DorkTemplate]:
    """
    Parses a multiline document or README file containing dork templates.
    """
    templates: list[DorkTemplate] = []
    seen_templates: set[str] = set()

    for line in content.splitlines():
        parsed = parse_dork_line(
            line,
            source_id=source_id,
            source_url=source_url,
            source_revision=source_revision,
            engine=engine,
        )
        if parsed and parsed.template not in seen_templates:
            seen_templates.add(parsed.template)
            templates.append(parsed)

    return templates

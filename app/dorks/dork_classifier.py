"""
Deterministic Dork Classifier — categorizes dork templates and assigns risk & safety levels.
"""

from __future__ import annotations

import re

from app.dorks.dork_safety import (
    BLOCKED_EXPLOIT_KEYWORDS,
    BLOCKED_PRIVATE_PERSON_KEYWORDS,
    BLOCKED_SENSITIVE_KEYWORDS,
    check_sensitive_keywords,
    extract_placeholders,
    validate_placeholders,
)
from app.dorks.models import ClassificationResult, DorkCategory, DorkSafetyStatus


def classify_dork_template(template_text: str, description: str = "") -> ClassificationResult:
    """
    Deterministically evaluates a dork template for safety, categorization, and execution eligibility.
    """
    reasons: list[str] = []
    combined_text = f"{template_text} {description}".lower()

    # 1. Check for sensitive keyword blocklists
    blocked_keywords = check_sensitive_keywords(combined_text)

    # Check for sensitive data exposure
    for pat in BLOCKED_SENSITIVE_KEYWORDS:
        if re.search(pat, combined_text):
            reasons.append(f"Contains sensitive credential/secret keyword pattern: {pat}")
            return ClassificationResult(
                category="sensitive_data",
                safety_status="blocked_sensitive",
                risk_level="high",
                blocked_keywords=blocked_keywords,
                reasons=reasons,
                safe_to_execute=False,
            )

    # Check for active exploit/vulnerability testing
    for pat in BLOCKED_EXPLOIT_KEYWORDS:
        if re.search(pat, combined_text):
            reasons.append(f"Contains active exploitation/vulnerability keyword pattern: {pat}")
            return ClassificationResult(
                category="exploit_testing",
                safety_status="blocked_exploitative",
                risk_level="high",
                blocked_keywords=blocked_keywords,
                reasons=reasons,
                safe_to_execute=False,
            )

    # Check for private person targeting / doxxing
    for pat in BLOCKED_PRIVATE_PERSON_KEYWORDS:
        if re.search(pat, combined_text):
            reasons.append(f"Contains private personal data/doxxing keyword pattern: {pat}")
            return ClassificationResult(
                category="person_targeting",
                safety_status="blocked_private_targeting",
                risk_level="high",
                blocked_keywords=blocked_keywords,
                reasons=reasons,
                safe_to_execute=False,
            )

    # 2. Check placeholders
    placeholders = extract_placeholders(template_text)
    if placeholders:
        is_valid_phs, ph_err = validate_placeholders(placeholders)
        if not is_valid_phs:
            reasons.append(ph_err or "Invalid placeholders")
            return ClassificationResult(
                category="sensitive_data",
                safety_status="blocked_sensitive",
                risk_level="high",
                blocked_keywords=blocked_keywords,
                reasons=reasons,
                safe_to_execute=False,
            )

    # 3. Categorize safe templates
    category: DorkCategory = "unknown"
    safety_status: DorkSafetyStatus = "safe"
    risk_level: str = "low"

    if "{username}" in template_text or "username" in combined_text:
        category = "username_search"
        reasons.append("Identified as safe public username search template.")
    elif "profile" in combined_text or "{public_profile_url}" in template_text:
        category = "public_profile"
        reasons.append("Identified as safe public profile lookup template.")
    elif "{domain}" in template_text or "site:" in template_text:
        if "filetype:pdf" in template_text or "filetype:doc" in template_text:
            category = "document_search"
            reasons.append("Identified as safe public domain document reference search.")
        else:
            category = "domain_search"
            reasons.append("Identified as safe public domain reference search.")
    elif "archive.org" in template_text or "wayback" in combined_text:
        category = "archive_search"
        reasons.append("Identified as safe public archive reference search.")
    elif "scam" in combined_text or "fraud" in combined_text:
        category = "fraud_report_search"
        reasons.append("Identified as public scam/fraud report reference search.")
    elif "github.com" in template_text and not blocked_keywords:
        category = "repository_search"
        reasons.append("Identified as public repository/topic search.")
    else:
        category = "url_search"
        safety_status = "catalogue_only"
        risk_level = "medium"
        reasons.append("Generic or unverified pattern kept as catalogue_only.")

    return ClassificationResult(
        category=category,
        safety_status=safety_status,
        risk_level=risk_level,  # type: ignore[arg-type]
        blocked_keywords=blocked_keywords,
        reasons=reasons,
        safe_to_execute=(safety_status == "safe"),
    )

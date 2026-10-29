"""
Knowledge Base Document Validator.

Validates front matter completeness, detects stale review dates,
checks for blocked keywords in dork templates, and detects duplicate IDs.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from app.knowledge.loader import KNOWLEDGE_ROOT
from app.knowledge.metadata import _parse_raw_frontmatter

logger = logging.getLogger(__name__)

# Max age before a document is flagged as stale
_STALE_DAYS = 90

# Blocked keywords that must never appear in approved dork templates
_DORK_BLOCKED_KEYWORDS = re.compile(
    r"\b(password|passwd|pwd|credentials|secret|token|api_key|apikey|"
    r"seed_phrase|mnemonic|private_key|dump|leaked|breach|pastebin\.com\s+intext:password)\b",
    re.IGNORECASE,
)

# Valid placeholder pattern for dork templates
_VALID_PLACEHOLDER_RE = re.compile(r"\{([a-z_]+)\}")
_ALLOWED_PLACEHOLDERS = {"username", "domain", "url", "display_name", "vpa", "email", "phone"}

# Required front matter fields per category
_REQUIRED_FIELDS: dict[str, list[str]] = {
    "system": ["id", "title", "category", "priority", "review_date", "version"],
    "tools": ["id", "title", "category", "tool_id", "input_types", "risk_level", "review_date"],
    "methodologies": ["id", "title", "category", "clue_type", "review_date"],
    "dorks": ["id", "title", "category", "status", "review_date"],
}


@dataclass
class ValidationError:
    file: str
    severity: str  # "ERROR" | "WARNING" | "INFO"
    message: str


@dataclass
class ValidationReport:
    errors: list[ValidationError] = field(default_factory=list)
    warnings: list[ValidationError] = field(default_factory=list)
    infos: list[ValidationError] = field(default_factory=list)
    checked: int = 0

    def add(self, v: ValidationError) -> None:
        if v.severity == "ERROR":
            self.errors.append(v)
        elif v.severity == "WARNING":
            self.warnings.append(v)
        else:
            self.infos.append(v)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0

    def summary(self) -> str:
        return (
            f"Checked {self.checked} documents: "
            f"{len(self.errors)} errors, {len(self.warnings)} warnings, {len(self.infos)} infos."
        )


def _check_required_fields(
    path: Path, fm: dict[str, Any], category: str, report: ValidationReport
) -> None:
    required = _REQUIRED_FIELDS.get(category, ["id", "title", "category", "review_date"])
    for f in required:
        if f not in fm:
            report.add(
                ValidationError(
                    file=str(path),
                    severity="ERROR",
                    message=f"Missing required front matter field: '{f}'",
                )
            )


def _check_stale(path: Path, fm: dict[str, Any], report: ValidationReport) -> None:
    review_date_raw = fm.get("review_date")
    if not review_date_raw:
        return
    try:
        review_date = date.fromisoformat(str(review_date_raw))
        age = date.today() - review_date
        if age > timedelta(days=_STALE_DAYS):
            report.add(
                ValidationError(
                    file=str(path),
                    severity="WARNING",
                    message=f"Document is stale: review_date={review_date} ({age.days} days ago)",
                )
            )
    except ValueError:
        report.add(
            ValidationError(
                file=str(path),
                severity="ERROR",
                message=f"Invalid review_date format: {review_date_raw!r} (expected YYYY-MM-DD)",
            )
        )


def _check_dork_template_safety(
    path: Path, body: str, fm: dict[str, Any], report: ValidationReport
) -> None:
    """Check that approved dork templates do not contain blocked keywords or invalid placeholders."""
    if fm.get("status") != "approved":
        return

    # Check for blocked keywords in template content
    matches = _DORK_BLOCKED_KEYWORDS.findall(body)
    if matches:
        report.add(
            ValidationError(
                file=str(path),
                severity="ERROR",
                message=f"Blocked keywords in approved dork template: {matches}",
            )
        )

    # Check for invalid placeholders
    placeholders = _VALID_PLACEHOLDER_RE.findall(body)
    invalid = [p for p in placeholders if p not in _ALLOWED_PLACEHOLDERS]
    if invalid:
        report.add(
            ValidationError(
                file=str(path),
                severity="ERROR",
                message=f"Invalid dork placeholders (not in allowlist): {invalid}",
            )
        )


def validate_all(knowledge_root: Path = KNOWLEDGE_ROOT) -> ValidationReport:
    """
    Validate all knowledge documents.

    Returns a ValidationReport with errors, warnings, and infos.
    """
    report = ValidationReport()
    seen_ids: dict[str, str] = {}

    if not knowledge_root.exists():
        report.add(
            ValidationError(
                file=str(knowledge_root),
                severity="ERROR",
                message="Knowledge root directory does not exist.",
            )
        )
        return report

    for md_path in sorted(knowledge_root.rglob("*.md")):
        report.checked += 1
        try:
            raw = md_path.read_text(encoding="utf-8")
        except OSError as exc:
            report.add(
                ValidationError(
                    file=str(md_path),
                    severity="ERROR",
                    message=f"Cannot read file: {exc}",
                )
            )
            continue

        fm, body = _parse_raw_frontmatter(raw)

        if not fm:
            report.add(
                ValidationError(
                    file=str(md_path),
                    severity="ERROR",
                    message="No YAML front matter found.",
                )
            )
            continue

        category = fm.get("category", "")
        doc_id = fm.get("id", "")

        # Duplicate ID check
        if doc_id:
            if doc_id in seen_ids:
                report.add(
                    ValidationError(
                        file=str(md_path),
                        severity="ERROR",
                        message=f"Duplicate document ID '{doc_id}' (also in {seen_ids[doc_id]})",
                    )
                )
            else:
                seen_ids[doc_id] = str(md_path)
        else:
            report.add(
                ValidationError(
                    file=str(md_path),
                    severity="ERROR",
                    message="Missing document ID in front matter.",
                )
            )

        # Required fields check
        _check_required_fields(md_path, fm, category, report)

        # Stale date check
        _check_stale(md_path, fm, report)

        # Dork safety check
        if category == "dorks":
            _check_dork_template_safety(md_path, body, fm, report)

    return report

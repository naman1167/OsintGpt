"""
Knowledge Base Markdown Front-Matter Parser.

Reads YAML front matter (delimited by ---) from knowledge documents.
Returns typed metadata objects.
"""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from typing import Any

import yaml

from app.knowledge.schemas import (
    DorkTemplateMeta,
    KnowledgeDocumentMeta,
    MethodologyMeta,
    SystemPolicyMeta,
    ToolRunbookMeta,
)

logger = logging.getLogger(__name__)

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _parse_raw_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """
    Split raw Markdown into (frontmatter_dict, body_text).
    Returns ({}, text) if no front matter is found.
    """
    m = _FRONTMATTER_RE.match(text)
    if not m:
        return {}, text

    try:
        fm = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as exc:
        logger.warning("YAML parse error in front matter: %s", exc)
        fm = {}

    body = text[m.end() :]
    return fm, body


def parse_document_meta(
    path: Path,
) -> KnowledgeDocumentMeta | None:
    """
    Parse a knowledge Markdown file and return typed metadata.
    Returns None if front matter is missing required fields.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        logger.error("Cannot read knowledge file %s: %s", path, exc)
        return None

    fm, _body = _parse_raw_frontmatter(text)
    if not fm:
        logger.warning("No front matter in %s", path)
        return None

    category = fm.get("category", "")
    fm["source_file"] = str(path)

    try:
        if category == "system":
            return SystemPolicyMeta(**fm)
        elif category == "tools":
            return ToolRunbookMeta(**fm)
        elif category == "methodologies":
            return MethodologyMeta(**fm)
        elif category == "dorks":
            return DorkTemplateMeta(**fm)
        else:
            return KnowledgeDocumentMeta(**fm)
    except Exception as exc:
        logger.warning("Metadata parse failed for %s: %s", path, exc)
        return None


def content_hash(text: str) -> str:
    """SHA-256 hex digest of document content for staleness detection."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

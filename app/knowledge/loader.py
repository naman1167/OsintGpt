"""
Knowledge Base Document Loader.

Reads and caches all Markdown files from the knowledge/ folder.
Provides raw text + metadata per document, without exposing content to the UI.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import NamedTuple

from app.knowledge.metadata import _parse_raw_frontmatter, content_hash, parse_document_meta
from app.knowledge.schemas import KnowledgeDocumentMeta

logger = logging.getLogger(__name__)

# Root of the knowledge base (relative to project root)
KNOWLEDGE_ROOT = Path(__file__).resolve().parents[2] / "knowledge"

# Simple in-process TTL cache: (loaded_at, documents)
_CACHE_TTL_SECONDS = 300  # 5 minutes
_cache: dict[str, tuple[float, LoadedDocument]] = {}


class LoadedDocument(NamedTuple):
    """A loaded knowledge document."""

    path: Path
    meta: KnowledgeDocumentMeta | None
    body: str
    raw_text: str
    content_hash: str


def _load_file(path: Path) -> LoadedDocument:
    """Load a single Markdown file from disk."""
    raw = path.read_text(encoding="utf-8")
    _fm, body = _parse_raw_frontmatter(raw)
    meta = parse_document_meta(path)
    return LoadedDocument(
        path=path,
        meta=meta,
        body=body,
        raw_text=raw,
        content_hash=content_hash(raw),
    )


def load_all_documents(force_reload: bool = False) -> list[LoadedDocument]:
    """
    Load all *.md files from the knowledge/ tree.
    Uses a per-file TTL cache to avoid repeated disk reads.
    """
    if not KNOWLEDGE_ROOT.exists():
        logger.warning("Knowledge root does not exist: %s", KNOWLEDGE_ROOT)
        return []

    docs: list[LoadedDocument] = []
    now = time.monotonic()

    for md_path in sorted(KNOWLEDGE_ROOT.rglob("*.md")):
        cache_key = str(md_path)
        entry = _cache.get(cache_key)
        cached_at, cached_doc = entry if entry is not None else (0.0, None)

        if not force_reload and cached_doc is not None and (now - cached_at) < _CACHE_TTL_SECONDS:
            docs.append(cached_doc)
        else:
            try:
                doc = _load_file(md_path)
                _cache[cache_key] = (now, doc)
                docs.append(doc)
            except OSError as exc:
                logger.error("Failed to load knowledge file %s: %s", md_path, exc)

    logger.debug("Loaded %d knowledge documents from %s", len(docs), KNOWLEDGE_ROOT)
    return docs


def load_system_documents() -> list[LoadedDocument]:
    """Load only system/ policy documents (always loaded, always included in retrieval)."""
    system_dir = KNOWLEDGE_ROOT / "system"
    if not system_dir.exists():
        return []
    return [_load_file(p) for p in sorted(system_dir.glob("*.md"))]


def load_documents_by_category(category: str) -> list[LoadedDocument]:
    """Load documents from a specific category subfolder."""
    cat_dir = KNOWLEDGE_ROOT / category
    if not cat_dir.exists():
        return []
    return [_load_file(p) for p in sorted(cat_dir.glob("*.md"))]

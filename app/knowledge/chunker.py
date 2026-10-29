"""
Knowledge Base Section Chunker.

Splits loaded Markdown documents into heading-level chunks for FTS5 indexing.
Each chunk is a (heading, content) pair with a stable unique ID.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field


@dataclass
class DocumentChunk:
    """A single section chunk from a knowledge document."""

    doc_id: str  # Matches KnowledgeDocumentMeta.id
    source_file: str
    heading: str  # H2 / H3 section heading
    content: str  # Text content under the heading
    chunk_id: str = field(default="")
    content_hash: str = field(default="")
    category: str = ""
    is_policy: bool = False

    def __post_init__(self) -> None:
        if not self.content_hash:
            self.content_hash = hashlib.sha256((self.heading + self.content).encode()).hexdigest()[
                :12
            ]
        if not self.chunk_id:
            self.chunk_id = f"{self.doc_id}::{self.heading[:40]}"

    def as_fts_row(self) -> dict[str, str]:
        """Convert to a row suitable for SQLite FTS5 insertion."""
        return {
            "chunk_id": self.chunk_id,
            "doc_id": self.doc_id,
            "source_file": self.source_file,
            "heading": self.heading,
            "content": self.content,
            "content_hash": self.content_hash,
            "category": self.category,
            "is_policy": "1" if self.is_policy else "0",
        }


_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)$", re.MULTILINE)


def chunk_document(
    doc_id: str,
    source_file: str,
    body: str,
    category: str = "",
    is_policy: bool = False,
) -> list[DocumentChunk]:
    """
    Split a Markdown body into section-level chunks.

    - H1 creates a "Document Overview" chunk with any text before the first H2/H3.
    - H2/H3 headings create individual chunks.
    - Chunks with empty content are skipped.
    """
    chunks: list[DocumentChunk] = []
    headings = list(_HEADING_RE.finditer(body))

    if not headings:
        # No headings — treat entire body as a single chunk
        if body.strip():
            chunks.append(
                DocumentChunk(
                    doc_id=doc_id,
                    source_file=source_file,
                    heading="(full document)",
                    content=body.strip(),
                    category=category,
                    is_policy=is_policy,
                )
            )
        return chunks

    for i, match in enumerate(headings):
        heading_level = len(match.group(1))
        heading_text = match.group(2).strip()

        # Content starts after the heading line, ends before the next heading
        content_start = match.end()
        content_end = headings[i + 1].start() if i + 1 < len(headings) else len(body)
        content = body[content_start:content_end].strip()

        # Skip H1 headers (document title) without content or only top-level titles
        if heading_level == 1 and not content:
            continue

        if content:
            chunks.append(
                DocumentChunk(
                    doc_id=doc_id,
                    source_file=source_file,
                    heading=heading_text,
                    content=content,
                    category=category,
                    is_policy=is_policy,
                )
            )

    return chunks

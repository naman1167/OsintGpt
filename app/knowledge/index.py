"""
Knowledge Base SQLite FTS5 Index Builder.

Builds and rebuilds a local full-text search index from knowledge documents.
Uses SQLite FTS5 with BM25 ranking for efficient zero-cost retrieval.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

from app.knowledge.chunker import chunk_document
from app.knowledge.loader import load_all_documents

logger = logging.getLogger(__name__)

# Default index location: inside the data/ directory
DEFAULT_INDEX_PATH = Path(__file__).resolve().parents[2] / "data" / "knowledge_index.db"


def get_connection(db_path: Path = DEFAULT_INDEX_PATH) -> sqlite3.Connection:
    """Return a SQLite connection with FTS5 support."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def build_index(db_path: Path = DEFAULT_INDEX_PATH, force_rebuild: bool = False) -> int:
    """
    Build (or rebuild) the FTS5 search index from all knowledge documents.

    Returns the number of chunks indexed.
    """
    conn = get_connection(db_path)
    cur = conn.cursor()

    # Create FTS5 virtual table if it doesn't exist
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS knowledge_meta (
            chunk_id    TEXT PRIMARY KEY,
            doc_id      TEXT NOT NULL,
            source_file TEXT NOT NULL,
            heading     TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            category    TEXT NOT NULL DEFAULT '',
            is_policy   INTEGER NOT NULL DEFAULT 0
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts
            USING fts5(
                chunk_id UNINDEXED,
                doc_id,
                heading,
                content,
                tokenize = 'porter ascii'
            );
    """)

    if force_rebuild:
        cur.execute("DELETE FROM knowledge_fts")
        cur.execute("DELETE FROM knowledge_meta")
        conn.commit()
        logger.info("Cleared existing FTS5 index for rebuild.")

    docs = load_all_documents(force_reload=True)
    chunk_count = 0

    for doc in docs:
        if doc.meta is None:
            logger.warning("Skipping document with no metadata: %s", doc.path)
            continue

        is_policy = doc.meta.category == "system"
        chunks = chunk_document(
            doc_id=doc.meta.id,
            source_file=str(doc.path),
            body=doc.body,
            category=doc.meta.category,
            is_policy=is_policy,
        )

        for chunk in chunks:
            row = chunk.as_fts_row()
            # Insert or replace into meta table
            cur.execute(
                """
                INSERT OR REPLACE INTO knowledge_meta
                    (chunk_id, doc_id, source_file, heading, content_hash, category, is_policy)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["chunk_id"],
                    row["doc_id"],
                    row["source_file"],
                    row["heading"],
                    row["content_hash"],
                    row["category"],
                    1 if is_policy else 0,
                ),
            )
            # Insert into FTS5 (delete first to handle updates)
            cur.execute("DELETE FROM knowledge_fts WHERE chunk_id = ?", (row["chunk_id"],))
            cur.execute(
                "INSERT INTO knowledge_fts (chunk_id, doc_id, heading, content) VALUES (?, ?, ?, ?)",
                (row["chunk_id"], row["doc_id"], row["heading"], row["content"]),
            )
            chunk_count += 1

    conn.commit()
    conn.close()
    logger.info("Knowledge index built: %d chunks indexed to %s", chunk_count, db_path)
    return chunk_count


def search(
    query: str,
    db_path: Path = DEFAULT_INDEX_PATH,
    limit: int = 10,
    policy_only: bool = False,
) -> list[dict[str, Any]]:
    """
    Search the FTS5 index using BM25 ranking.

    Returns a list of result dicts with: chunk_id, doc_id, source_file,
    heading, content, category, is_policy, score.
    """
    if not db_path.exists():
        logger.warning(
            "Knowledge index not found at %s. Run `python -m app.knowledge index`.", db_path
        )
        return []

    conn = get_connection(db_path)
    cur = conn.cursor()

    try:
        if policy_only:
            cur.execute(
                """
                SELECT
                    f.chunk_id, f.doc_id, f.heading, f.content,
                    m.source_file, m.category, m.is_policy,
                    bm25(knowledge_fts) AS score
                FROM knowledge_fts f
                JOIN knowledge_meta m ON f.chunk_id = m.chunk_id
                WHERE knowledge_fts MATCH ? AND m.is_policy = 1
                ORDER BY score
                LIMIT ?
                """,
                (query, limit),
            )
        else:
            cur.execute(
                """
                SELECT
                    f.chunk_id, f.doc_id, f.heading, f.content,
                    m.source_file, m.category, m.is_policy,
                    bm25(knowledge_fts) AS score
                FROM knowledge_fts f
                JOIN knowledge_meta m ON f.chunk_id = m.chunk_id
                WHERE knowledge_fts MATCH ?
                ORDER BY score
                LIMIT ?
                """,
                (query, limit),
            )
        return [dict(row) for row in cur.fetchall()]
    except sqlite3.OperationalError as exc:
        logger.error("FTS5 search error for query=%r: %s", query, exc)
        return []
    finally:
        conn.close()


def get_all_by_category(
    category: str,
    db_path: Path = DEFAULT_INDEX_PATH,
) -> list[dict[str, Any]]:
    """Retrieve all chunks for a given category (e.g., 'system')."""
    if not db_path.exists():
        return []

    conn = get_connection(db_path)
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT
                f.chunk_id, f.doc_id, f.heading, f.content,
                m.source_file, m.category, m.is_policy
            FROM knowledge_fts f
            JOIN knowledge_meta m ON f.chunk_id = m.chunk_id
            WHERE m.category = ?
            ORDER BY m.doc_id, f.heading
            """,
            (category,),
        )
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()

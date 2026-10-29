"""
Provenance and cryptographic tracking for dork sources and templates.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def compute_sha256(data: str | bytes | dict[str, Any]) -> str:
    """Computes deterministic SHA-256 hash."""
    if isinstance(data, dict):
        serialized = json.dumps(data, sort_keys=True, default=str)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    if isinstance(data, str):
        return hashlib.sha256(data.encode("utf-8")).hexdigest()
    return hashlib.sha256(data).hexdigest()


def generate_source_id(source_url: str, revision: str = "main") -> str:
    """Creates a deterministic short source ID based on URL and revision."""
    raw = f"{source_url.strip().lower()}@{revision.strip()}"
    return f"SRC-{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:8].upper()}"


def generate_dork_id(template: str, engine: str = "google") -> str:
    """Creates a deterministic short dork ID based on template text and engine."""
    raw = f"{engine.strip().lower()}::{template.strip()}"
    return f"DORK-{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:8].upper()}"


def build_provenance_attribution(
    source_url: str,
    revision: str,
    retrieved_at: str,
    content_hash: str,
) -> str:
    """Builds a human-readable attribution string for evidence provenance."""
    short_hash = content_hash[:12] if content_hash else "unknown"
    return (
        f"Source: {source_url} (rev: {revision}, retrieved: {retrieved_at}, sha256: {short_hash})"
    )

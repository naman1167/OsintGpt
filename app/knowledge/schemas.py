"""
Knowledge Base Pydantic Schemas.

Typed models for knowledge document metadata extracted from YAML front matter.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class KnowledgeDocumentMeta(BaseModel):
    """Base metadata for any knowledge document."""

    id: str = Field(..., description="Unique document ID, e.g. 'system/safety-policy'")
    title: str
    category: Literal["system", "tools", "methodologies", "dorks", "sources"]
    review_date: date
    version: str = "1.0"
    source_file: str = ""  # Populated by loader, not front matter


class SystemPolicyMeta(KnowledgeDocumentMeta):
    """Metadata for system-level policy documents."""

    priority: Literal["mandatory"] = "mandatory"
    category: Literal["system"] = "system"


class ToolRunbookMeta(KnowledgeDocumentMeta):
    """Metadata for tool runbook documents."""

    tool_id: str  # One or more tool IDs (comma-separated string or list)
    input_types: list[str] = Field(default_factory=list)
    risk_level: Literal["low", "medium", "high"] = "low"
    network_required: bool = False
    category: Literal["tools"] = "tools"

    @field_validator("tool_id", mode="before")
    @classmethod
    def normalise_tool_id(cls, v: object) -> str:
        """Accept list or comma-separated string."""
        if isinstance(v, list):
            return ",".join(str(x) for x in v)
        return str(v)


class MethodologyMeta(KnowledgeDocumentMeta):
    """Metadata for investigation methodology documents."""

    clue_type: (
        str  # Comma-separated clue types, e.g. "username" or "crypto_address,transaction_hash"
    )
    category: Literal["methodologies"] = "methodologies"

    @field_validator("clue_type", mode="before")
    @classmethod
    def normalise_clue_type(cls, v: object) -> str:
        if isinstance(v, list):
            return ",".join(str(x) for x in v)
        return str(v)

    def clue_type_list(self) -> list[str]:
        return [c.strip() for c in self.clue_type.split(",") if c.strip()]


class DorkTemplateMeta(KnowledgeDocumentMeta):
    """Metadata for dork template documents."""

    status: Literal["approved", "blocked", "policy"] = "approved"
    clue_type: str = ""  # Empty for policy docs
    category: Literal["dorks"] = "dorks"


# ---------------------------------------------------------------------------
# Knowledge retrieval result
# ---------------------------------------------------------------------------


class KnowledgeChunk(BaseModel):
    """A single retrieved knowledge chunk from the FTS5 index."""

    doc_id: str
    source_file: str
    heading: str
    content: str
    content_hash: str
    score: float = 0.0
    category: str = ""
    is_policy: bool = False  # True for system/ documents

    def as_context_block(self) -> str:
        """Format chunk as a Gemini context block."""
        tag = "[POLICY]" if self.is_policy else "[KNOWLEDGE]"
        return f"{tag} {self.doc_id} | {self.heading}\nSource: {self.source_file}\n{self.content}\n"

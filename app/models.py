import datetime
from typing import Optional

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(nullable=False)
    purpose: Mapped[str] = mapped_column(nullable=False)
    authorization_acknowledged: Mapped[bool] = mapped_column(default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow, nullable=False
    )
    retention_until: Mapped[datetime.datetime | None] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(default="active", nullable=False)  # active, closed, deleted

    inputs: Mapped[list["TargetInput"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    tool_runs: Mapped[list["ToolRun"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    evidence: Mapped[list["Evidence"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    relationships: Mapped[list["Relationship"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    branches: Mapped[list["InvestigationBranch"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    conversations: Mapped[list["Conversation"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )



class TargetInput(Base):
    __tablename__ = "target_inputs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    type: Mapped[str] = mapped_column(
        nullable=False
    )  # username, profile_url, display_name, email, phone, upi, image_ref, notes
    original_value: Mapped[str] = mapped_column(nullable=False)
    normalized_value: Mapped[str] = mapped_column(nullable=False)
    sha256: Mapped[str] = mapped_column(
        nullable=False
    )  # sha256 of normalized_value to check uniqueness/collision
    created_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.utcnow, nullable=False
    )

    case: Mapped["Case"] = relationship(back_populates="inputs")


class ToolRun(Base):
    __tablename__ = "tool_runs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    tool_name: Mapped[str] = mapped_column(nullable=False)
    tool_version: Mapped[str] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(
        default="pending", nullable=False
    )  # pending, running, success, partial, blocked, error, cancelled
    started_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.utcnow, nullable=False
    )
    finished_at: Mapped[datetime.datetime | None] = mapped_column(nullable=True)
    query_count: Mapped[int] = mapped_column(default=0, nullable=False)
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)

    case: Mapped["Case"] = relationship(back_populates="tool_runs")
    evidence: Mapped[list["Evidence"]] = relationship(back_populates="tool_run")


class Evidence(Base):
    __tablename__ = "evidence"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    tool_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("tool_runs.id", ondelete="SET NULL"), nullable=True
    )
    source_url: Mapped[str | None] = mapped_column(nullable=True)
    source_domain: Mapped[str | None] = mapped_column(nullable=True)
    source_type: Mapped[str] = mapped_column(
        nullable=False
    )  # e.g. search_result, classification, text_fetch, manual
    retrieved_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.utcnow, nullable=False
    )
    title: Mapped[str | None] = mapped_column(nullable=True)
    snippet_or_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_value: Mapped[str | None] = mapped_column(nullable=True)
    content_hash: Mapped[str] = mapped_column(
        nullable=False
    )  # hash to detect and merge duplicate findings
    status: Mapped[str] = mapped_column(
        default="unverified_lead", nullable=False
    )  # public_fact, source_claim, unverified_lead, blocked, error, not_checked
    confidence: Mapped[str] = mapped_column(default="low", nullable=False)  # low, medium, high
    verification_status: Mapped[str] = mapped_column(
        default="unverified", nullable=False
    )  # unverified, verified, rejected

    case: Mapped["Case"] = relationship(back_populates="evidence")
    tool_run: Mapped[Optional["ToolRun"]] = relationship(back_populates="evidence")


class Relationship(Base):
    __tablename__ = "relationships"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    from_evidence_id: Mapped[int] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False
    )
    to_evidence_id: Mapped[int] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False
    )
    relationship_type: Mapped[str] = mapped_column(nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[str] = mapped_column(default="low", nullable=False)
    human_verified: Mapped[bool] = mapped_column(default=False, nullable=False)

    case: Mapped["Case"] = relationship(back_populates="relationships")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    timestamp: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.utcnow, nullable=False
    )
    action: Mapped[str] = mapped_column(
        nullable=False
    )  # e.g. case_created, query_executed, export_report
    details: Mapped[str | None] = mapped_column(Text, nullable=True)


class InvestigationBranch(Base):
    __tablename__ = "investigation_branches"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    branch_id: Mapped[str] = mapped_column(unique=True, index=True, nullable=False)
    parent_branch_id: Mapped[str | None] = mapped_column(nullable=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    trigger_evidence_ids: Mapped[str] = mapped_column(Text, nullable=False)  # JSON array string
    entity_value: Mapped[str] = mapped_column(nullable=False)
    entity_type: Mapped[str] = mapped_column(nullable=False)
    action: Mapped[str] = mapped_column(nullable=False)
    objective: Mapped[str] = mapped_column(nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        default="proposed", nullable=False
    )  # proposed, validated, rejected, queued, running, completed, failed, cancelled, skipped
    depth: Mapped[int] = mapped_column(default=1, nullable=False)
    priority: Mapped[float] = mapped_column(default=0.5, nullable=False)
    expected_value: Mapped[str] = mapped_column(default="medium", nullable=False)  # low, medium, high
    risk: Mapped[str] = mapped_column(default="low", nullable=False)  # low, medium, high
    stop_condition: Mapped[str | None] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_evidence_ids: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array string
    created_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.utcnow, nullable=False
    )
    started_at: Mapped[datetime.datetime | None] = mapped_column(nullable=True)
    completed_at: Mapped[datetime.datetime | None] = mapped_column(nullable=True)

    case: Mapped["Case"] = relationship(back_populates="branches")


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(primary_key=True, index=True)  # UUID
    workspace_id: Mapped[str | None] = mapped_column(index=True, nullable=True)
    case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=True)
    title: Mapped[str] = mapped_column(nullable=False, default="New Investigation")
    purpose: Mapped[str] = mapped_column(nullable=False, default="Victim Assistance")
    initial_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(nullable=False, default="active")  # active, archived
    phase: Mapped[str] = mapped_column(nullable=False, default="idle")
    state_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow, nullable=False
    )

    case: Mapped[Optional["Case"]] = relationship(back_populates="conversations")
    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="ChatMessage.id"
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    message_id: Mapped[str] = mapped_column(unique=True, index=True, nullable=False)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=True)
    role: Mapped[str] = mapped_column(nullable=False)  # "user" | "ai" | "system" | "pivot"
    content: Mapped[str] = mapped_column(Text, nullable=False)
    message_type: Mapped[str] = mapped_column(default="text", nullable=False)  # text | plan | scan | pivot | followup
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON: pivots, follow-up chips, clues
    created_at: Mapped[datetime.datetime] = mapped_column(
        default=datetime.datetime.utcnow, nullable=False
    )

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


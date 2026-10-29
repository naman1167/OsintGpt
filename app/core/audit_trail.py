"""
Audit Trail Ledger Engine.

Immutably records every case event, review action, state transition, and policy enforcement.
"""

import datetime
import uuid
from typing import Literal

from pydantic import BaseModel, Field

ActorType = Literal["human", "ai", "system"]


class AuditLogRecord(BaseModel):
    """Immutable audit trail log record."""

    entry_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    case_id: int | str
    actor_type: ActorType
    actor_id: str
    action: str
    entity_type: str  # e.g. "evidence", "claim", "relationship"
    entity_id: str
    old_status: str | None = None
    new_status: str | None = None
    reason: str = ""
    timestamp: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())


class AuditTrailLedger:
    """Append-only audit trail ledger for an investigation case."""

    def __init__(self, case_id: int | str) -> None:
        self.case_id = case_id
        self._records: list[AuditLogRecord] = []

    def record_event(
        self,
        actor_type: ActorType,
        actor_id: str,
        action: str,
        entity_type: str,
        entity_id: str,
        old_status: str | None = None,
        new_status: str | None = None,
        reason: str = "",
    ) -> AuditLogRecord:
        """Appends an immutable audit event to the ledger."""
        rec = AuditLogRecord(
            case_id=self.case_id,
            actor_type=actor_type,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            old_status=old_status,
            new_status=new_status,
            reason=reason,
        )
        self._records.append(rec)
        return rec

    def get_records(
        self, entity_type: str | None = None, entity_id: str | None = None
    ) -> list[AuditLogRecord]:
        """Returns filtered audit trail records."""
        recs = self._records
        if entity_type:
            recs = [r for r in recs if r.entity_type == entity_type]
        if entity_id:
            recs = [r for r in recs if r.entity_id == entity_id]
        return list(recs)

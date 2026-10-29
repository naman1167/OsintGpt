"""
OpenTrace Local — Investigation Schemas.
"""

from __future__ import annotations

import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.indicator import IndicatorCreate


class InvestigationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    purpose: Literal[
        "fraud_reporting",
        "scam_evidence_collection",
        "security_research",
        "journalism",
        "ctf_education",
    ] = "scam_evidence_collection"
    authorization_acknowledged: bool = Field(
        default=False,
        description="User confirms lawful basis and compliance with privacy boundaries",
    )
    initial_indicators: list[IndicatorCreate] = Field(default_factory=list)
    notes: str = ""


class InvestigationUpdate(BaseModel):
    name: str | None = None
    notes: str | None = None
    status: Literal["active", "archived", "deleted"] | None = None


class InvestigationResponse(BaseModel):
    id: str
    name: str
    purpose: str
    authorization_acknowledged: bool
    status: Literal["active", "archived", "deleted"] = "active"
    notes: str = ""
    indicators_count: int = 0
    findings_count: int = 0
    created_at: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())

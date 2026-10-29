"""
OpenTrace Local — Indicator Schemas.
"""

from __future__ import annotations

import datetime
from typing import Literal

from pydantic import BaseModel, Field

IndicatorType = Literal[
    "username",
    "instagram_username",
    "email",
    "phone",
    "domain",
    "url",
    "ip",
    "crypto_address",
    "upi_vpa",
    "image_file",
    "chat_export",
    "file_hash",
]


class IndicatorCreate(BaseModel):
    type: IndicatorType
    raw_value: str = Field(min_length=1, max_length=2000)
    notes: str = ""


class IndicatorResponse(BaseModel):
    id: str
    investigation_id: str
    type: IndicatorType
    raw_value: str
    normalized_value: str
    value_hash: str
    notes: str = ""
    created_at: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())

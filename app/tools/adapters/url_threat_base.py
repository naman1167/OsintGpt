import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.tools.osint_base import OSINTStatus


class URLHeuristicSignal(BaseModel):
    name: str = Field(..., description="Short identifier of the heuristic rule")
    severity: Literal["info", "warning", "suspicious"] = Field(
        default="info", description="Technical severity level"
    )
    description: str = Field(..., description="Factual explanation of the observation")


class URLHeuristicResult(BaseModel):
    original_url: str
    normalized_url: str
    scheme: str
    host: str
    port: int
    is_ip_literal: bool = False
    is_punycode: bool = False
    signals: list[URLHeuristicSignal] = Field(default_factory=list)
    confidence: Literal["low", "medium", "high"] = "low"
    limitations: list[str] = Field(default_factory=list)
    status: OSINTStatus = "success"


class FileHashResult(BaseModel):
    file_name: str
    file_size_bytes: int
    sha256: str
    sha1: str
    md5: str
    calculated_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )
    confidence: Literal["high"] = "high"
    limitations: list[str] = Field(default_factory=list)
    status: OSINTStatus = "success"


class URLThreatResult(BaseModel):
    query_target: str
    query_type: Literal["url", "domain", "hash"]
    threat_found: bool = False
    threat_type: str | None = None
    vendor_tags: list[str] = Field(default_factory=list)
    first_seen: str | None = None
    urlhaus_status: str | None = None
    reporter: str | None = None
    source_url: str
    retrieved_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )
    confidence: Literal["low", "medium", "high"] = "medium"
    limitations: list[str] = Field(default_factory=list)
    status: OSINTStatus = "success"

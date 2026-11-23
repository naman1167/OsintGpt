import datetime

from pydantic import BaseModel, ConfigDict, Field


class TargetInputCreate(BaseModel):
    type: str = Field(
        ..., description="username, profile_url, display_name, email, phone, upi, image_ref, notes"
    )
    original_value: str = Field(..., description="The raw input clue")


class TargetInputResponse(BaseModel):
    id: int
    case_id: int
    type: str
    original_value: str
    normalized_value: str
    sha256: str
    created_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)


class ToolRunResponse(BaseModel):
    id: int
    case_id: int
    tool_name: str
    tool_version: str
    status: str
    started_at: datetime.datetime
    finished_at: datetime.datetime | None = None
    query_count: int
    error_code: str | None = None

    model_config = ConfigDict(from_attributes=True)


class EvidenceResponse(BaseModel):
    id: int
    case_id: int
    tool_run_id: int | None = None
    source_url: str | None = None
    source_domain: str | None = None
    source_type: str
    retrieved_at: datetime.datetime
    title: str | None = None
    snippet_or_excerpt: str | None = None
    raw_value: str | None = None
    normalized_value: str | None = None
    content_hash: str
    status: str
    confidence: str
    verification_status: str

    model_config = ConfigDict(from_attributes=True)


class RelationshipCreate(BaseModel):
    from_evidence_id: int
    to_evidence_id: int
    relationship_type: str
    reason: str
    confidence: str = "low"


class RelationshipResponse(BaseModel):
    id: int
    case_id: int
    from_evidence_id: int
    to_evidence_id: int
    relationship_type: str
    reason: str
    confidence: str
    human_verified: bool

    model_config = ConfigDict(from_attributes=True)


class CaseCreate(BaseModel):
    title: str = Field(..., min_length=1)
    purpose: str = Field(..., min_length=1)
    authorization_acknowledged: bool = Field(
        ..., description="Must acknowledge authorization to run investigation"
    )
    notes: str | None = None
    retention_days: int | None = Field(default=30, ge=1, le=365)


class CaseResponse(BaseModel):
    id: int
    title: str
    purpose: str
    authorization_acknowledged: bool
    notes: str | None = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    retention_until: datetime.datetime | None = None
    status: str
    inputs: list[TargetInputResponse] = []
    tool_runs: list[ToolRunResponse] = []
    evidence: list[EvidenceResponse] = []
    relationships: list[RelationshipResponse] = []

    model_config = ConfigDict(from_attributes=True)


class AuditLogResponse(BaseModel):
    id: int
    timestamp: datetime.datetime
    action: str
    details: str | None = None

    model_config = ConfigDict(from_attributes=True)


class EnrichmentRequest(BaseModel):
    tool_name: str = Field(..., description="Name of the OSINT tool adapter to run")
    target_input_id: int = Field(..., description="ID of the target input clue to enrich")
    user_confirmed: bool = Field(
        default=False, description="User confirmation for medium/high risk enrichment"
    )
    authorization_scope: str | None = Field(
        default=None, description="Scope authorization (e.g. 'phishing_fraud_verification')"
    )
    dkim_selector: str | None = Field(
        default=None, description="Optional DKIM selector explicitly supplied by user"
    )


class BranchProposal(BaseModel):
    action: str = Field(..., description="Tool adapter name to execute")
    input_value: str = Field(..., description="Input string value to query")
    input_type: str = Field(..., description="Type of input clue (domain, username, etc.)")
    trigger_evidence_ids: list[int] = Field(
        default_factory=list, description="IDs of evidence triggering this branch"
    )
    reason: str = Field(..., description="Reason/justification for proposing this branch")
    objective: str = Field(..., description="Investigative objective")
    expected_discoveries: list[str] = Field(
        default_factory=list, description="Expected information discoveries"
    )
    risk: str = Field(default="low", description="low, medium, or high")
    expected_value: str = Field(default="medium", description="low, medium, or high")
    stop_condition: str | None = Field(
        default=None, description="Condition under which to stop this branch"
    )


class BranchResponse(BaseModel):
    id: int
    branch_id: str
    parent_branch_id: str | None = None
    case_id: int
    trigger_evidence_ids: list[int] = []
    entity_value: str
    entity_type: str
    action: str
    objective: str
    reason: str
    status: str
    depth: int
    priority: float
    expected_value: str
    risk: str
    stop_condition: str | None = None
    rejection_reason: str | None = None
    result_evidence_ids: list[int] = []
    created_at: datetime.datetime
    started_at: datetime.datetime | None = None
    completed_at: datetime.datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class BranchActionRequest(BaseModel):
    rejection_reason: str | None = None


class InvestigationTreeResponse(BaseModel):
    case_id: int
    total_branches: int
    active_branches: int
    completed_branches: int
    rejected_branches: int
    current_depth: int
    max_depth: int
    branches: list[BranchResponse] = []


# ── OSINT Platform Taxonomy & Rich Profile Models ───────────────────────────


from enum import Enum


class PlatformCategory(str, Enum):
    MAJOR_SOCIAL = "major_social"
    SOCIAL_IDENTITY = "social_identity"
    TECH_DEV = "tech_dev"
    GAMING = "gaming"
    WRITING_READING = "writing_reading"
    CREATIVE_ART = "creative_art"
    MUSIC_AUDIO = "music_audio"
    COMMERCE_FINANCE = "commerce_finance"
    DESIGN_MODDING = "design_modding"
    VIDEO_STREAMING = "video_streaming"
    WEB3_CRYPTO = "web3_crypto"
    MISC = "misc"


class PlatformDefinition(BaseModel):
    id: str
    label: str
    category: PlatformCategory
    accent_color: str
    icon: str | None = None
    url_template: str | None = None


class SocialProfileCard(BaseModel):
    id: str | int
    platform_id: str
    platform_label: str
    category: str
    accent_color: str
    url: str
    display_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    joined_date: str | None = None
    account_age_band: str | None = None
    last_active_band: str | None = None
    activity_kind: str | None = None
    location: str | None = None
    country_name: str | None = None
    followers_count: int | None = None
    following_count: int | None = None
    posts_count: int | None = None
    former_usernames: list[str] = []
    has_email: bool = False
    linked_platforms: list[str] = []
    mailbox_domains: list[str] = []
    verified_badge: bool = False
    instances: int | None = None


class ScanRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Username, email, or phone number to scan")
    mode: str = Field(default="auto", description="auto | username | email | phone")
    depth: int = Field(default=1, ge=1, le=4, description="Recursive deep search depth (1-4)")
    featured: str | None = Field(default=None, description="Featured platform slug to focus on")



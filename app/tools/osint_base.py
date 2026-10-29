import datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

# Valid tool execution statuses
OSINTStatus = Literal[
    "success",
    "partial",
    "invalid_input",
    "private_material_rejected",
    "not_configured",
    "disabled",
    "unauthorized_scope",
    "confirmation_required",
    "rate_limited",
    "quota_exceeded",
    "blocked",
    "timeout",
    "error",
    "not_checked",
    "manual_action_required",
    "sensitive_data_rejected",
    "authorization_required",
    "catalogue_only",
]


class OSINTToolMetadata(BaseModel):
    """
    Metadata defining capabilities, input requirements, risk levels, and terms of an OSINT tool.
    """

    name: str = Field(
        ...,
        description="Unique slug name of the tool (e.g. ipquery, hunter_email_verifier, dns_domain)",
    )
    display_name: str = Field(..., description="Human-readable title")
    description: str = Field(
        ..., description="Clear explanation of the tool's capabilities and purpose"
    )
    supported_inputs: list[str] = Field(
        ...,
        description="List of accepted input types (e.g. ['ip'], ['email'], ['phone'], ['domain'])",
    )
    risk_level: Literal["low", "medium", "high"] = Field(
        default="low",
        description="Risk level: 'low' for passive unauthenticated lookup, 'medium' for authenticated/external third-party, 'high' for active probing",
    )
    required_api_keys: list[str] = Field(
        default_factory=list, description="List of required environment variable keys"
    )
    rate_limit_per_minute: int = Field(default=60, description="Max requests per minute")
    default_cache_ttl: int = Field(default=86400, description="Default cache TTL in seconds")
    terms_url: str = Field(..., description="Official terms of service or documentation URL")
    privacy_notes: str = Field(
        ..., description="Notes regarding what data is transmitted to the third party"
    )
    limitations_disclaimer: str = Field(
        ..., description="Mandatory factual limitation warning for analysis reports"
    )


class OSINTToolInput(BaseModel):
    """
    Input container passed into an OSINT tool execution.
    """

    input_type: str = Field(
        ..., description="Type of target input (e.g. 'ip', 'email', 'phone', 'domain')"
    )
    value: str = Field(..., description="Raw or normalized value to inspect")
    case_id: int | None = Field(default=None, description="Associated case ID")
    user_confirmed: bool = Field(
        default=False, description="User confirmation for medium/high risk operations"
    )
    authorization_scope: str | None = Field(
        default=None,
        description="Authorization scope (e.g. 'owned_domain', 'authorized_assessment', 'phishing_fraud_verification', 'training_lab')",
    )
    dkim_selector: str | None = Field(
        default=None, description="Optional DKIM selector explicitly supplied by investigator"
    )


class OSINTEvidenceData(BaseModel):
    """
    Structured finding produced by an OSINT tool ready for evidence conversion.
    """

    source_url: str = Field(..., description="The exact API endpoint or public reference URL")
    source_domain: str = Field(..., description="The domain of the data provider")
    source_type: str = Field(
        ...,
        description="Category of source, e.g. ip_intelligence, email_verification, phone_metadata, domain_dns",
    )
    title: str = Field(..., description="Short descriptive title of finding")
    snippet_or_excerpt: str = Field(..., description="Contextual excerpt with essential indicators")
    raw_data: dict[str, Any] = Field(default_factory=dict, description="Redacted raw JSON data")
    normalized_fields: dict[str, Any] = Field(
        default_factory=dict, description="Extracted standard key-value fields"
    )
    confidence: str = Field(default="low", description="Confidence rating: low, medium, high")
    limitations: list[str] = Field(
        default_factory=list, description="List of specific investigative caveats"
    )


class OSINTToolOutput(BaseModel):
    """
    Structured outcome of an OSINT tool run.
    """

    provider_name: str = Field(..., description="Name of the tool provider")
    tool_version: str = Field(default="1.0.0", description="Version of the adapter")
    status: OSINTStatus = Field(..., description="Execution status")
    input_type: str = Field(..., description="Type of target input queried")
    input_value: str = Field(..., description="Target input value queried")
    evidence_items: list[OSINTEvidenceData] = Field(
        default_factory=list, description="Findings produced"
    )
    error_message: str | None = Field(
        default=None, description="Human-readable error details if failed"
    )
    cached: bool = Field(default=False, description="True if response was served from local cache")
    retrieved_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat(),
        description="Timestamp of execution",
    )
    disclaimer: str | None = Field(
        default=None, description="General disclaimer applicable to output"
    )


class PhoneLookupResult(BaseModel):
    """
    Dedicated schema for phone number validation and numbering intelligence.
    """

    original_input: str
    normalized_e164: str | None = None
    country_code: int | None = None
    region: str | None = None
    possible: bool = False
    valid: bool = False
    number_type: str | None = None
    carrier: str | None = None
    timezones: list[str] = Field(default_factory=list)
    source: str = "local"
    provider: str
    retrieved_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )
    confidence: Literal["low", "medium", "high"] = "low"
    limitations: list[str] = Field(default_factory=list)
    status: OSINTStatus = "success"


class DomainLookupResult(BaseModel):
    """
    Dedicated schema for domain, DNS, SPF, DMARC, DKIM, and RDAP registration metadata.
    """

    original_input: str
    normalized_domain: str
    registrable_domain: str | None = None
    tld: str | None = None
    a_records: list[str] = Field(default_factory=list)
    aaaa_records: list[str] = Field(default_factory=list)
    mx_records: list[dict[str, Any]] = Field(default_factory=list)
    ns_records: list[str] = Field(default_factory=list)
    txt_records: list[str] = Field(default_factory=list)
    spf_present: bool = False
    spf_summary: str | None = None
    dmarc_present: bool = False
    dmarc_policy: str | None = None
    dkim_checked: bool = False
    dkim_selector: str | None = None
    rdap_status: str | None = None
    registrar: str | None = None
    registration_date: str | None = None
    update_date: str | None = None
    expiration_date: str | None = None
    domain_statuses: list[str] = Field(default_factory=list)
    source: str = "dns/rdap"
    provider: str
    retrieved_at: str = Field(
        default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat()
    )
    confidence: Literal["low", "medium", "high"] = "medium"
    limitations: list[str] = Field(default_factory=list)
    status: OSINTStatus = "success"


class OSINTToolProvider(Protocol):
    """
    Protocol that every external OSINT adapter must implement.
    """

    metadata: OSINTToolMetadata

    async def health_check(self) -> bool:
        """
        Validates whether the provider is currently reachable and configured.
        """
        ...

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        """
        Executes the OSINT enrichment lookup safely with timeouts, retries, caching,
        and structured error handling without raising uncaught exceptions.
        """
        ...

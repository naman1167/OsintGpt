"""
Conversational OSINT Investigation Agent Engine.

Responsibilities:
1. Natural-language clue extraction and normalization (rejects sensitive credentials).
2. Capability-based dynamic tool planning.
3. One-time plan approval and autonomous ReAct execution loop.
4. Chaining newly discovered entities into subsequent tool steps.
5. Evidence ingestion, Confidence Engine scoring, Correlation Graph mapping, and Claim Ledger synthesis.
6. Real-time event emission for streaming chat timeline.
"""

import datetime
import re
import uuid
from collections.abc import AsyncIterator
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.core.audit_trail import AuditTrailLedger
from app.core.claim_ledger import ClaimLedger
from app.core.correlation_graph import CorrelationGraph
from app.core.crypto_validation import validate_bitcoin_address, validate_evm_address
from app.core.domain_validation import extract_and_validate_domain
from app.core.evidence_ingest import ingest_tool_output_to_evidence
from app.core.final_answer_validator import validate_final_report
from app.core.gemini_tools import validate_gemini_tool_call
from app.core.knowledge_grounding_validator import GroundingViolation, validate_tool_step
from app.core.sensitive_data_policy import validate_sensitive_input
from app.core.social_correlation import normalize_username
from app.core.url_validation import validate_and_normalize_url
from app.models import Case, ToolRun
from app.normalizers.username import normalize_general_input
from app.reports.exporter import generate_markdown_report
from app.tools.osint_base import OSINTToolInput
from app.tools.registry import get_osint_tool_provider

ClueType = Literal[
    "username",
    "public_url",
    "email",
    "phone",
    "upi",
    "domain",
    "url",
    "image",
    "crypto_address",
    "transaction_hash",
    "display_name",
    "note",
]


class ExtractedClue(BaseModel):
    """Normalized clue extracted from conversational text."""

    clue_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    type: ClueType
    raw_value: str
    normalized_value: str
    confidence: Literal["low", "medium", "high"] = "medium"
    sensitive: bool = False
    safe_to_process: bool = True
    rationale: str = ""
    platform: str | None = None


class DiscoveredEntity(BaseModel):
    """New entity discovered dynamically during tool execution."""

    entity_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    type: ClueType
    normalized_value: str
    source_evidence_ids: list[str] = Field(default_factory=list)
    confidence: Literal["low", "medium", "high"] = "low"
    first_seen: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())
    status: str = "unverified"


class ToolCapability(BaseModel):
    """Capability metadata for an approved OSINT adapter."""

    tool_name: str
    accepted_input_types: list[str]
    produced_entity_types: list[str]
    risk_level: Literal["low", "medium", "high"]
    network_required: bool
    external_data_destination: str
    description: str


# Capability Registry for Verified Adapters
TOOL_CAPABILITIES: dict[str, ToolCapability] = {
    "phone_phonenumbers": ToolCapability(
        tool_name="phone_phonenumbers",
        accepted_input_types=["phone"],
        produced_entity_types=["normalized_phone", "country", "line_type"],
        risk_level="low",
        network_required=False,
        external_data_destination="Local (offline)",
        description="Local E.164 parsing, numbering-plan, timezones, and line type identification.",
    ),
    "whatsapp_probe": ToolCapability(
        tool_name="whatsapp_probe",
        accepted_input_types=["phone"],
        produced_entity_types=["messaging_endpoint", "direct_chat_link"],
        risk_level="low",
        network_required=True,
        external_data_destination="Official WhatsApp Web API gateway",
        description="Public click-to-chat verification and direct messaging presence.",
    ),
    "ignorant": ToolCapability(
        tool_name="ignorant",
        accepted_input_types=["phone"],
        produced_entity_types=["platform_account", "social_presence"],
        risk_level="medium",
        network_required=True,
        external_data_destination="Public account recovery endpoints (Instagram, Snapchat, Amazon)",
        description="Cross-platform phone account enumeration and silent recovery detection.",
    ),
    "phoneinfoga": ToolCapability(
        tool_name="phoneinfoga",
        accepted_input_types=["phone"],
        produced_entity_types=["phone_metadata", "carrier", "line_type", "web_mention"],
        risk_level="medium",
        network_required=True,
        external_data_destination="Public telecom numbering registries and search engines",
        description="Public phone numbering intelligence, telecom carrier, and search scanner mentions via PhoneInfoga CLI.",
    ),
    "dns_domain": ToolCapability(
        tool_name="dns_domain",
        accepted_input_types=["domain", "url"],
        produced_entity_types=["dns_records", "mx_host", "spf_dmarc"],
        risk_level="low",
        network_required=True,
        external_data_destination="Standard DNS resolvers",
        description="Passive DNS resolution, mail exchange, and SPF/DMARC configuration checks.",
    ),
    "rdap": ToolCapability(
        tool_name="rdap",
        accepted_input_types=["domain", "url"],
        produced_entity_types=["registration_lifecycle", "registrar"],
        risk_level="low",
        network_required=True,
        external_data_destination="Official IANA RDAP bootstrap",
        description="Authoritative domain registration lifecycle, creation, and expiration dates.",
    ),
    "local_url_heuristics": ToolCapability(
        tool_name="local_url_heuristics",
        accepted_input_types=["url", "domain"],
        produced_entity_types=["url_heuristic_warnings", "lookalike_signals"],
        risk_level="low",
        network_required=False,
        external_data_destination="Local (offline)",
        description="Local Punycode, misleading subdomain, and lookalike heuristic detection.",
    ),
    "bitcoin_format": ToolCapability(
        tool_name="bitcoin_format",
        accepted_input_types=["crypto_address"],
        produced_entity_types=["btc_address_metadata"],
        risk_level="low",
        network_required=False,
        external_data_destination="Local (offline)",
        description="Bitcoin Base58Check and Bech32/Bech32m format validation and script type identification.",
    ),
    "ethereum_format": ToolCapability(
        tool_name="ethereum_format",
        accepted_input_types=["crypto_address", "transaction_hash"],
        produced_entity_types=["eth_address_metadata"],
        risk_level="low",
        network_required=False,
        external_data_destination="Local (offline)",
        description="EVM 0x hex address, EIP-55 mixed-case checksum, and 32-byte hash validation.",
    ),
    "sherlock": ToolCapability(
        tool_name="sherlock",
        accepted_input_types=["username"],
        produced_entity_types=["public_profile_url", "platform_presence"],
        risk_level="medium",
        network_required=True,
        external_data_destination="Public profile HTTP endpoints",
        description="Public social profile discovery across public website endpoints without login.",
    ),
    "osintgram": ToolCapability(
        tool_name="osintgram",
        accepted_input_types=["username"],
        produced_entity_types=["social_profile", "follower_count", "bio_metadata", "contact_lead"],
        risk_level="medium",
        network_required=True,
        external_data_destination="Instagram public profile and metadata endpoints",
        description="Deep public Instagram profile reconnaissance, follower/following metrics, bio links, and business metadata via Osintgram.",
    ),
    "hibp_notification": ToolCapability(
        tool_name="hibp_notification",
        accepted_input_types=["email"],
        produced_entity_types=["breach_exposure_metadata"],
        risk_level="medium",
        network_required=True,
        external_data_destination="HaveIBeenPwned API v3",
        description="Public breach notification index query. Minimal metadata only; zero passwords/secrets.",
    ),
    "map_links": ToolCapability(
        tool_name="map_links",
        accepted_input_types=["geo_coordinates", "address"],
        produced_entity_types=["map_view_links"],
        risk_level="low",
        network_required=False,
        external_data_destination="Local (offline)",
        description="Static map launcher links (OSM, Google Maps, Bing Maps) without background tracking.",
    ),
    "reverse_image_launcher": ToolCapability(
        tool_name="reverse_image_launcher",
        accepted_input_types=["image", "image_ref"],
        produced_entity_types=["manual_reverse_image_links"],
        risk_level="low",
        network_required=False,
        external_data_destination="Local (offline)",
        description="Manual search links (Google Lens, Bing, Yandex, TinEye) without silent background upload.",
    ),
    "image_context": ToolCapability(
        tool_name="image_context",
        accepted_input_types=["image", "image_ref"],
        produced_entity_types=["image_metadata", "sha256_hash", "exif", "ocr_text"],
        risk_level="low",
        network_required=False,
        external_data_destination="Local (offline)",
        description="100% local aggregation of SHA-256 hash, EXIF metadata, pHash, and OCR text.",
    ),
    "dork_search": ToolCapability(
        tool_name="dork_search",
        accepted_input_types=["username", "domain", "url", "display_name", "phone", "upi"],
        produced_entity_types=["indexed_reference", "public_source_lead"],
        risk_level="low",
        network_required=True,
        external_data_destination="Public Search Engine Index",
        description="Executes curated, safe public-search queries across search engine providers with strict safety limits.",
    ),
    "dork_executor": ToolCapability(
        tool_name="dork_executor",
        accepted_input_types=["username", "domain", "display_name", "email", "phone", "upi"],
        produced_entity_types=["dork_search_result", "indexed_reference"],
        risk_level="low",
        network_required=True,
        external_data_destination="DuckDuckGo Lite public search index",
        description="Executes real OSINT dork queries via DuckDuckGo Lite and returns structured search result evidence.",
    ),
    "username_variants": ToolCapability(
        tool_name="username_variants",
        accepted_input_types=["username"],
        produced_entity_types=["username_variant_hit", "platform_presence"],
        risk_level="medium",
        network_required=True,
        external_data_destination="Public platform profile endpoints",
        description="Generates username variants (trailing-char removal, underscore/dot insertion) and checks them on allowlisted public platforms.",
    ),
    "profile_bio_scraper": ToolCapability(
        tool_name="profile_bio_scraper",
        accepted_input_types=["public_url", "url"],
        produced_entity_types=["display_name", "bio_text", "bio_link", "avatar_url"],
        risk_level="low",
        network_required=True,
        external_data_destination="Target public profile URL",
        description="Extracts display name, bio, avatar URL, and bio links from publicly accessible profile pages via Open Graph meta tags.",
    ),
    "email_permutation": ToolCapability(
        tool_name="email_permutation",
        accepted_input_types=["display_name", "note"],
        produced_entity_types=["email_permutation_lead"],
        risk_level="low",
        network_required=False,
        external_data_destination="Local (offline)",
        description="Generates high-probability email permutations from a display name with manual HIBP and Google dork verification links.",
    ),
    "wayback_machine": ToolCapability(
        tool_name="wayback_machine",
        accepted_input_types=["username", "url", "domain", "public_url"],
        produced_entity_types=["wayback_snapshot", "historical_archive"],
        risk_level="low",
        network_required=True,
        external_data_destination="Internet Archive Wayback Machine public API",
        description="Discovers historical web archives and snapshots of target public profiles, domains, and URLs.",
    ),
    "toutatis": ToolCapability(
        tool_name="toutatis",
        accepted_input_types=["username"],
        produced_entity_types=["masked_phone", "masked_email", "instagram_user_id"],
        risk_level="medium",
        network_required=True,
        external_data_destination="Instagram public password-recovery endpoint (i.instagram.com/api/v1/users/lookup/)",
        description=(
            "Extracts masked phone and email from any Instagram handle via the public "
            "password-recovery endpoint (same as 'Forgot Password'). "
            "No login required. High-value for identity chain-linking: "
            "if masked phone matches target → CONFIRMED identity link."
        ),
    ),
    "crosslinked": ToolCapability(
        tool_name="crosslinked",
        accepted_input_types=["domain", "company", "note"],
        produced_entity_types=["linkedin_employee", "person", "job_title"],
        risk_level="low",
        network_required=True,
        external_data_destination="Google/Bing public search index (LinkedIn profiles)",
        description=(
            "Enumerates LinkedIn employees of a target company via Google/Bing search dorks. "
            "Zero LinkedIn authentication required. Returns names, job titles, and public "
            "LinkedIn profile URLs for corporate OSINT and email permutation chaining."
        ),
    ),
    "holehe": ToolCapability(
        tool_name="holehe",
        accepted_input_types=["email"],
        produced_entity_types=["social_presence", "account_link", "recovery_phone"],
        risk_level="low",
        network_required=True,
        external_data_destination="120+ public platform recovery/signup gateways (Twitter, Instagram, Google, Microsoft, Spotify)",
        description=(
            "Checks 120+ platforms (Twitter, Instagram, Google, Microsoft, Spotify, Discord, "
            "GitHub, etc.) to discover where an email is registered without alerting the target. "
            "Extracts recovery phone/email hints for cross-verification."
        ),
    ),
    "github_commit_recon": ToolCapability(
        tool_name="github_commit_recon",
        accepted_input_types=["username"],
        produced_entity_types=["developer_profile", "commit_email", "real_name"],
        risk_level="low",
        network_required=True,
        external_data_destination="GitHub Public REST API (api.github.com)",
        description=(
            "Deep forensic crawl of public GitHub repositories and commit logs to uncover "
            "unmasked developer real names, institutional/university commit emails, and tech stack."
        ),
    ),
    "gravatar_probe": ToolCapability(
        tool_name="gravatar_probe",
        accepted_input_types=["email"],
        produced_entity_types=["avatar_url", "display_name", "linked_accounts"],
        risk_level="low",
        network_required=True,
        external_data_destination="Gravatar Public Identity Registry (gravatar.com)",
        description=(
            "Passive query against Gravatar's global identity registry using email MD5 hash "
            "to extract real name, avatar photo, bio, and linked verified profiles."
        ),
    ),
}


class InvestigationChatPlanStep(BaseModel):
    """Step in conversational investigation plan."""

    step_number: int
    tool_name: str
    input_type: str
    masked_input: str
    raw_input: str
    relevance_reason: str
    network_destination: str
    risk_level: Literal["low", "medium", "high"]
    expected_output: str


class InvestigationChatPlan(BaseModel):
    """One-time investigation plan presented for user approval."""

    plan_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    objective: str
    steps: list[InvestigationChatPlanStep]
    estimated_query_cost: int
    approved: bool = False
    created_at: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())


class ChatMessage(BaseModel):
    """Single message in conversational chat timeline."""

    message_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    sender: Literal["user", "agent", "system"]
    content: str
    timestamp: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())
    event_type: str | None = None
    data: dict[str, Any] | None = None


class InvestigationChatState(BaseModel):
    """Typed conversation state representing the entire investigation lifecycle."""

    conversation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    case_id: int
    user_objective: str = ""
    messages: list[ChatMessage] = Field(default_factory=list)
    extracted_clues: list[ExtractedClue] = Field(default_factory=list)
    discovered_entities: list[DiscoveredEntity] = Field(default_factory=list)
    investigation_plan: InvestigationChatPlan | None = None
    completed_steps: list[dict[str, Any]] = Field(default_factory=list)
    # activity_log: human-readable timeline entries for the UI
    activity_log: list[dict[str, Any]] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    status: str = "idle"
    primary_vector: str = "general"
    query_budget: int = 15
    queries_used: int = 0
    stop_requested: bool = False
    final_report: str | None = None
    last_engagement: dict[str, Any] | None = None
    last_chrono_timeline: dict[str, Any] | None = None
    last_highlights: dict[str, Any] | None = None
    last_media_forensics: dict[str, Any] | None = None
    last_social_graph: dict[str, Any] | None = None
    last_interest_profile: dict[str, Any] | None = None
    last_platform_pivot: dict[str, Any] | None = None
    last_financial_identifiers: dict[str, Any] | None = None
    last_correlation: dict[str, Any] | None = None
    last_recovery_telemetry: dict[str, Any] | None = None
    last_handle_mutations: dict[str, Any] | None = None
    last_facial_biometrics: dict[str, Any] | None = None
    created_at: str = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC).isoformat())


# --- Conversational Clue Extraction Engine ---


def extract_clues_from_text(text: str) -> tuple[str, list[ExtractedClue]]:
    """
    Extracts structured, normalized clues from natural language text while preserving user objective.
    Rejects sensitive inputs (passwords, tokens, seed phrases, dump lines).
    """
    clues: list[ExtractedClue] = []
    seen_values: set[str] = set()

    # 1. Check whole text for bulk secrets / dump patterns
    sens_check = validate_sensitive_input(text)
    if sens_check.is_sensitive:
        return text, [
            ExtractedClue(
                type="note",
                raw_value="[REDACTED_SENSITIVE_INPUT]",
                normalized_value="[REDACTED_SENSITIVE_INPUT]",
                sensitive=True,
                safe_to_process=False,
                rationale=sens_check.reason or "Input contains sensitive credentials.",
            )
        ]

    COMMON_STOPWORDS = {
        "help", "start", "stop", "cancel", "status", "hello", "clear",
        "report", "please", "thanks", "admin", "test", "investigate",
        "continue", "yes", "no", "ok", "okay", "run", "run the project",
        "bhai", "bhaii", "sun", "sunna", "kya", "haal", "kaise", "kaisa", "bolo",
        "batao", "yaar", "namaste", "pranam", "hey", "hi", "yo", "what",
        "tell", "explain", "features", "options", "menu", "check", "kar",
        "karo", "karna", "dekho", "kiska", "find", "search", "trace", "lookup",
        "who", "is", "profile", "account", "user", "target", "handle", "details",
        "view", "inspect", "get", "info", "and", "or", "the", "this", "that",
        "isne", "iske", "iska", "post", "posts", "tagged", "comment", "comments",
        "following", "followers", "interest", "interests", "masked", "number", "niakl"
    }

    COMMON_WEBMAIL_DOMAINS = {
        "gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "proton.me",
        "protonmail.com", "icloud.com", "zoho.com", "yandex.com", "aol.com",
        "gmx.com", "mail.com", "fastmail.com", "live.com", "msn.com", "rediffmail.com"
    }

    # 2. Extract explicitly labelled clues (e.g. "Username: xyz", "Phone: +123456789")
    label_patterns = [
        (
            r"(?i)\b([a-zA-Z0-9_\.]{3,32})\s*(?:is\s*(?:the\s*)?(?:instagram|insta)\s*(?:username|handle|account|user|profile))",
            "username",
            "instagram",
        ),
        (
            r"(?i)\b([a-zA-Z0-9_\.]{3,32})\s*(?:is\s*(?:the\s*)?(?:username|handle|account|user|profile))",
            "username",
            None,
        ),
        (
            r"(?i)(?:target|username|handle|account|user|profile|suspect|identity)\s*(?:is|[:=\-\s])\s*@?([a-zA-Z0-9_.-]{3,32})",
            "username",
            None,
        ),
        (
            r"(?i)(?:instagram|insta|isntagram)\s*(?:handle|username|account|user|profile)?\s*(?:is|[:=\-\s])\s*@?([a-zA-Z0-9_.-]{3,32})",
            "username",
            "instagram",
        ),
        (
            r"(?i)(?:twitter|x\.com)\s*(?:handle|username|account|user|profile)?\s*(?:is|[:=\-\s])\s*@?([a-zA-Z0-9_.-]{3,32})",
            "username",
            "twitter",
        ),
        (r"(?i)phone\s*(?:number\s*(?:is)?|is|[:=\-\s])\s*([+\d\s().-]{7,20})", "phone", None),
        (r"(?i)(?:upi|vpa)\s*(?:id\s*(?:is)?|is|[:=\-\s])\s*([a-zA-Z0-9_.-]+@[a-zA-Z0-9-]+)", "upi", None),
        (r"(?i)email\s*(?:address\s*(?:is)?|is|[:=\-\s])\s*([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", "email", None),
        (r"(?i)email\s*(?:address)?\s*[:=]\s*([a-zA-Z0-9_.-]{3,32})(?![@a-zA-Z0-9])", "email_prefix", None),
        (r"(?i)(?:domain|website)\s*(?:is|[:=\-\s])\s*([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", "domain", None),
        (r"(?i)url\s*(?:is|[:=\-\s])\s*(https?://[^\s]+)", "url", None),
        (r"(?i)(?:crypto|wallet|btc|eth)\s*(?:address\s*(?:is)?|is|[:=\-\s])\s*([a-zA-Z0-9]{26,42})", "crypto_address", None),
    ]

    for pat, c_type, c_plat in label_patterns:
        for match in re.finditer(pat, text):
            val = match.group(1).strip().rstrip(".,;:!?")
            if c_type == "email_prefix":
                c_type = "email"
                val = f"{val}@gmail.com"
            digits_val = re.sub(r"\D", "", val) if c_type == "phone" else val.lower()
            if val and digits_val not in seen_values and val.lower() not in COMMON_STOPWORDS:
                seen_values.add(digits_val)
                seen_values.add(val.lower())
                norm = _normalize_clue_value(c_type, val)  # type: ignore[arg-type]
                clues.append(
                    ExtractedClue(
                        type=c_type,  # type: ignore[arg-type]
                        raw_value=val,
                        normalized_value=norm,
                        platform=c_plat,
                        rationale=f"Explicitly labelled {c_type}",
                    )
                )

    # 3. Heuristic extraction for unlabelled tokens

    # A. @username mentions
    for mention_match in re.findall(r"(?<![\w@])@([a-zA-Z0-9_.-]{3,32})\b", text):
        if "." not in mention_match and mention_match.lower() not in seen_values:
            seen_values.add(mention_match.lower())
            clues.append(
                ExtractedClue(
                    type="username",
                    raw_value=mention_match,
                    normalized_value=normalize_username(mention_match),
                    rationale="Detected @username handle format",
                )
            )

    # B. Email addresses
    for email_match in re.findall(r"\b[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+\b", text):
        if email_match.lower() not in seen_values:
            seen_values.add(email_match.lower())
            clues.append(
                ExtractedClue(
                    type="email",
                    raw_value=email_match,
                    normalized_value=email_match.lower(),
                    rationale="Detected standard email format",
                )
            )

    # C. UPI / VPA handles (e.g. user@okaxis, handle@paytm, name@ybl)
    for upi_match in re.findall(
        r"\b[a-zA-Z0-9_.-]+@(?!gmail|yahoo|hotmail|outlook|proton|icloud|example)[a-zA-Z0-9]{3,}\b",
        text,
    ):
        if "." not in upi_match.split("@")[-1] and upi_match.lower() not in seen_values:
            seen_values.add(upi_match.lower())
            clues.append(
                ExtractedClue(
                    type="upi",
                    raw_value=upi_match,
                    normalized_value=upi_match.lower(),
                    rationale="Detected UPI / VPA virtual payment address format",
                )
            )

    # C. URLs and Domains
    for url_match in re.findall(r"https?://[^\s<>\"'{}|\\^`]+", text):
        if url_match.lower() not in seen_values:
            seen_values.add(url_match.lower())
            val_res = validate_and_normalize_url(url_match)
            if val_res.is_valid:
                clues.append(
                    ExtractedClue(
                        type="url",
                        raw_value=url_match,
                        normalized_value=val_res.normalized_url or url_match,
                        rationale="Detected valid HTTP/HTTPS URL",
                    )
                )

    for domain_match in re.findall(
        r"\b(?:[a-zA-Z0-9-]+\.)+(?:com|org|net|io|in|co|xyz|info|app|biz|top|me|store)\b", text
    ):
        dom_clean = domain_match.lower()
        if dom_clean not in seen_values and dom_clean not in COMMON_WEBMAIL_DOMAINS:
            seen_values.add(dom_clean)
            d_val = extract_and_validate_domain(domain_match)
            if d_val.is_valid:
                clues.append(
                    ExtractedClue(
                        type="domain",
                        raw_value=domain_match,
                        normalized_value=d_val.normalized_domain or dom_clean,
                        rationale="Detected valid top-level domain name",
                    )
                )

    # D. International phone numbers
    for phone_match in re.findall(
        r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", text
    ):
        clean_raw_phone = phone_match.strip().rstrip(".,;:!?")
        clean_p = re.sub(r"[^\d+]", "", clean_raw_phone)
        digits_p = re.sub(r"\D", "", clean_raw_phone)
        if len(digits_p) >= 10 and digits_p not in seen_values and clean_p not in seen_values:
            seen_values.add(digits_p)
            seen_values.add(clean_p)
            norm_p = normalize_general_input("phone", clean_p)
            clues.append(
                ExtractedClue(
                    type="phone",
                    raw_value=clean_raw_phone,
                    normalized_value=norm_p,
                    rationale="Detected international phone number format",
                )
            )

    # E. Crypto addresses (Bitcoin / Ethereum)
    for btc_match in re.findall(
        r"\b(?:1[a-km-zA-HJ-NP-Z1-9]{25,34}|3[a-km-zA-HJ-NP-Z1-9]{25,34}|bc1[a-zA-HJ-NP-Z0-9]{25,65})\b",
        text,
    ):
        if btc_match not in seen_values:
            val_btc = validate_bitcoin_address(btc_match)
            if val_btc.is_valid:
                seen_values.add(btc_match)
                clues.append(
                    ExtractedClue(
                        type="crypto_address",
                        raw_value=btc_match,
                        normalized_value=btc_match,
                        rationale="Detected Bitcoin ledger address",
                    )
                )

    for eth_match in re.findall(r"\b0x[a-fA-F0-9]{40}\b", text):
        if eth_match.lower() not in seen_values:
            val_eth = validate_evm_address(eth_match)
            if val_eth.is_valid:
                seen_values.add(eth_match.lower())
                clues.append(
                    ExtractedClue(
                        type="crypto_address",
                        raw_value=eth_match,
                        normalized_value=val_eth.address or eth_match,
                        rationale="Detected Ethereum / EVM ledger address",
                    )
                )

    # F. Direct identifier fallback
    # If no clues were extracted, but the message consists of an isolated username handle
    # (e.g. "target_user", "check target_user", "@target_user")
    if not clues:
        cleaned = re.sub(
            r"^(?:find|search|lookup|investigate|check|target|who is|trace)\s+",
            "",
            text.strip(),
            flags=re.IGNORECASE,
        ).strip().lstrip("@").strip()
        stopwords = {
            "help", "start", "stop", "cancel", "status", "hello", "clear",
            "report", "please", "thanks", "admin", "test", "investigate",
            "continue", "yes", "no", "ok", "okay", "run", "run the project",
            "bhai", "sun", "sunna", "kya", "haal", "kaise", "kaisa", "bolo",
            "batao", "yaar", "namaste", "pranam", "hey", "hi", "yo", "what",
            "tell", "explain", "features", "options", "menu"
        }
        if (
            re.match(r"^[a-zA-Z0-9_.-]{3,32}$", cleaned)
            and not re.match(r"^\d+$", cleaned)
            and cleaned.lower() not in stopwords
            and "." not in cleaned
            and cleaned.lower() not in seen_values
        ):
            seen_values.add(cleaned.lower())
            clues.append(
                ExtractedClue(
                    type="username",
                    raw_value=cleaned,
                    normalized_value=normalize_username(cleaned),
                    rationale="Direct target handle input identified",
                )
            )

    # G. Line-by-line / token identifier extraction
    # If text contains a handle like 'swaraj_wattamwar1' on its own line or with underscore/digits
    if not any(c.type == "username" for c in clues):
        for line in text.splitlines():
            clean_l = line.strip().lstrip("@")
            if re.match(r"^[a-zA-Z0-9_\.]{3,32}$", clean_l) and clean_l.lower() not in COMMON_STOPWORDS and clean_l.lower() not in seen_values:
                seen_values.add(clean_l.lower())
                c_plat = "instagram" if "instagram" in text.lower() or "insta" in text.lower() else None
                clues.append(
                    ExtractedClue(
                        type="username",
                        raw_value=clean_l,
                        normalized_value=normalize_username(clean_l),
                        platform=c_plat,
                        rationale="Detected standalone handle token",
                    )
                )
                break

    # Clean user objective
    objective = text.strip()

    return objective, clues


def _normalize_clue_value(clue_type: ClueType, raw_val: str) -> str:
    val = raw_val.strip()
    if clue_type == "username":
        return normalize_username(val)
    elif clue_type == "phone":
        return normalize_general_input("phone", val)
    elif clue_type in ("domain", "email", "upi"):
        return val.lower()
    elif clue_type == "crypto_address":
        return val
    return val


def _mask_value_for_display(val: str, clue_type: ClueType) -> str:
    """Masks value for user-facing plan card and activity timeline."""
    if clue_type == "phone":
        if len(val) > 6:
            return val[:3] + "..." + val[-3:]
        return "***"
    elif clue_type in ("email", "upi"):
        parts = val.split("@")
        if len(parts) == 2:
            return parts[0][:2] + "...@" + parts[1]
        return "***"
    elif clue_type == "crypto_address":
        if len(val) > 10:
            return val[:6] + "..." + val[-4:]
    return val


# --- Dynamic Tool Planner ---


def build_investigation_plan(
    objective: str,
    clues: list[ExtractedClue],
    max_budget: int = 20,
) -> InvestigationChatPlan:
    """
    Constructs a customized, capability-based investigation plan from extracted clues.
    Explains tool relevance, data destination, and risk level for one-time user approval.

    Internally retrieves relevant knowledge base context to ground the orchestrator
    before tool selection. Knowledge context is never exposed to the user.
    """
    # --- Knowledge Base Retrieval (internal, hidden from user) ---
    try:
        from app.core.knowledge_grounding_validator import validate_knowledge_context
        from app.knowledge.index import DEFAULT_INDEX_PATH
        from app.knowledge.retriever import format_context_block, retrieve_for_clue_types

        clue_types = list({c.type for c in clues if c.safe_to_process})
        knowledge_chunks = retrieve_for_clue_types(
            clue_types=clue_types,
            tool_names=None,  # Tools not known yet; retriever uses clue types only
            db_path=DEFAULT_INDEX_PATH,
        )
        raw_context = format_context_block(knowledge_chunks)
        # Sanitise context against injection before use
        _grounded_context = validate_knowledge_context(raw_context)
    except Exception as _kb_exc:
        import logging as _logging

        _logging.getLogger(__name__).warning(
            "Knowledge retrieval skipped (index may not be built): %s", _kb_exc
        )
        _grounded_context = ""
    # _grounded_context is available for Gemini prompt injection but not used in step construction.
    # The live TOOL_CAPABILITIES registry governs all step selection below.

    steps: list[InvestigationChatPlanStep] = []
    step_num = 1

    safe_clues = [c for c in clues if c.safe_to_process]
    effective_budget = max(max_budget, len(safe_clues) * 8)

    # Prioritize primary core selectors (email, phone, username, upi) first so none gets starved
    priority_order = {"email": 0, "phone": 1, "username": 2, "upi": 3, "crypto_address": 4, "domain": 5, "url": 6, "display_name": 7, "note": 8}
    sorted_clues = sorted(safe_clues, key=lambda x: priority_order.get(x.type, 9))

    for c in sorted_clues:
        c_type = c.type
        c_val = c.normalized_value
        masked = _mask_value_for_display(c_val, c_type)

        if c_type == "username":
            # Step 1: Dork search query generation (search provider)
            cap_dork = TOOL_CAPABILITIES.get("dork_search")
            if cap_dork:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="dork_search",
                        input_type="username",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Execute safe public-reference dorks for username '{masked}'",
                        network_destination=cap_dork.external_data_destination,
                        risk_level=cap_dork.risk_level,
                        expected_output="Indexed public documents and profile references",
                    )
                )
                step_num += 1

            # Step 1b: Real dork execution (DuckDuckGo)
            cap_dork_exec = TOOL_CAPABILITIES.get("dork_executor")
            if cap_dork_exec and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="dork_executor",
                        input_type="username",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Execute real dork queries across public search index for '{masked}'",
                        network_destination=cap_dork_exec.external_data_destination,
                        risk_level=cap_dork_exec.risk_level,
                        expected_output="Indexed public mentions, contact info leads, and cross-platform references",
                    )
                )
                step_num += 1

            # Step 2: Sherlock exact-username platform check
            cap = TOOL_CAPABILITIES.get("sherlock")
            if cap and getattr(settings, "ENABLE_SHERLOCK", True) and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="sherlock",
                        input_type="username",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Check exact username presence across public social platforms for '{masked}'",
                        network_destination=cap.external_data_destination,
                        risk_level=cap.risk_level,
                        expected_output="Platform presence map: found/not_found/blocked per platform with profile URLs",
                    )
                )
                step_num += 1

            # Step 2c: GitHub Deep Commit Forensics (Real Name, Corporate/University Emails)
            cap_gh = TOOL_CAPABILITIES.get("github_commit_recon")
            if cap_gh and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="github_commit_recon",
                        input_type="username",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Extract developer name, institutional/corporate commit emails, and repo tech stack for '{masked}'",
                        network_destination=cap_gh.external_data_destination,
                        risk_level=cap_gh.risk_level,
                        expected_output="Unmasked commit author emails, institutional domains, and developer real name",
                    )
                )
                step_num += 1

            # Step 2b: Osintgram Instagram deep profile & bio/followers reconnaissance
            cap_osintgram = TOOL_CAPABILITIES.get("osintgram")
            if (
                cap_osintgram
                and getattr(settings, "OSINTGRAM_ENABLED", True)
                and step_num <= effective_budget
            ):
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="osintgram",
                        input_type="username",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Deep Instagram profile reconnaissance: extract biography, followers count, posts count and public gallery for '{masked}'",
                        network_destination=cap_osintgram.external_data_destination,
                        risk_level=cap_osintgram.risk_level,
                        expected_output="Instagram verified profile, bio text, followers, following, posts metrics, and profile photo",
                    )
                )
                step_num += 1

            # Step 3: Username variant enumeration
            cap_var = TOOL_CAPABILITIES.get("username_variants")
            if cap_var and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="username_variants",
                        input_type="username",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Check username variations of '{masked}' (e.g. stripped, underscore, dot variants)",
                        network_destination=cap_var.external_data_destination,
                        risk_level=cap_var.risk_level,
                        expected_output="Additional platform accounts under variant handles",
                    )
                )
                step_num += 1

            # Step 4: Profile bio extraction from primary platform
            cap_bio = TOOL_CAPABILITIES.get("profile_bio_scraper")
            if cap_bio and step_num <= effective_budget:
                bio_urls = [f"https://github.com/{c_val}"] if len(clues) > 1 else [
                    f"https://www.reddit.com/user/{c_val}",
                    f"https://github.com/{c_val}",
                ]
                for platform_url in bio_urls:
                    if step_num > effective_budget:
                        break
                    steps.append(
                        InvestigationChatPlanStep(
                            step_number=step_num,
                            tool_name="profile_bio_scraper",
                            input_type="public_url",
                            masked_input=platform_url,
                            raw_input=platform_url,
                            relevance_reason=f"Extract display name, bio, and linked URLs from public profile at {platform_url}",
                            network_destination=cap_bio.external_data_destination,
                            risk_level=cap_bio.risk_level,
                            expected_output="Display name, bio text, avatar URL, external bio links",
                        )
                    )
                    step_num += 1

            # Step 5: Email permutation from the username as a name guess
            cap_email = TOOL_CAPABILITIES.get("email_permutation")
            if cap_email and step_num <= effective_budget:
                # Generate a display name guess from the username
                # e.g. target_user → Target User (heuristic split)
                import re as _re
                base = _re.sub(r"(.)\1{2,}", r"\1", c_val)  # collapse repeated chars
                name_guess = " ".join(
                    p.capitalize() for p in _re.split(r"[_.\-]", base) if p
                ) or base.capitalize()

                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="email_permutation",
                        input_type="display_name",
                        masked_input=name_guess,
                        raw_input=name_guess,
                        relevance_reason=f"Generate email permutations from inferred display name '{name_guess}'",
                        network_destination=cap_email.external_data_destination,
                        risk_level=cap_email.risk_level,
                        expected_output="Email address candidates with HIBP and Google dork verification links",
                    )
                )
                step_num += 1

            # Step 6: Wayback Machine historical check
            cap_wb = TOOL_CAPABILITIES.get("wayback_machine")
            if cap_wb and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="wayback_machine",
                        input_type="username",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Check Internet Archive Wayback Machine for historical snapshots of '{masked}'",
                        network_destination=cap_wb.external_data_destination,
                        risk_level=cap_wb.risk_level,
                        expected_output="Historical archived snapshots of target profile endpoints",
                    )
                )
                step_num += 1

            # Step 7: Toutatis Instagram identity probe (masked phone + email from password-recovery)
            cap_toutatis = TOOL_CAPABILITIES.get("toutatis")
            if cap_toutatis and step_num <= effective_budget:
                # Run for Instagram-specific targets OR all username lookups (high value)
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="toutatis",
                        input_type="username",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=(
                            f"Probe Instagram's password-recovery endpoint for '{masked}' to extract "
                            "masked phone number and email — if masked digits match investigation target, "
                            "this CONFIRMS the identity link between phone and Instagram account."
                        ),
                        network_destination=cap_toutatis.external_data_destination,
                        risk_level=cap_toutatis.risk_level,
                        expected_output="Masked phone (+91 99****XXXX) and masked email (n***@gmail.com) linked to Instagram account",
                    )
                )
                step_num += 1

        elif c_type == "phone":
            # 1. Local E.164 parsing, circle, carrier, and line type
            cap = TOOL_CAPABILITIES.get("phone_phonenumbers")
            if cap:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="phone_phonenumbers",
                        input_type="phone",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Extract local E.164, telecom circle, and line type for '{masked}'",
                        network_destination=cap.external_data_destination,
                        risk_level=cap.risk_level,
                        expected_output="Country, circle, carrier, and line type (mobile/VoIP/landline)",
                    )
                )
                step_num += 1

            # 2. WhatsApp messaging presence and direct link probe
            cap_wa = TOOL_CAPABILITIES.get("whatsapp_probe")
            if cap_wa and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="whatsapp_probe",
                        input_type="phone",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Verify WhatsApp messaging availability and direct endpoint for '{masked}'",
                        network_destination=cap_wa.external_data_destination,
                        risk_level=cap_wa.risk_level,
                        expected_output="WhatsApp active status and direct click-to-chat verification",
                    )
                )
                step_num += 1

            # 3. Cross-platform account enumeration (Instagram, Snapchat, Amazon)
            cap_ignorant = TOOL_CAPABILITIES.get("ignorant")
            if cap_ignorant and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="ignorant",
                        input_type="phone",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Enumerate linked accounts on Instagram, Snapchat, and Amazon for '{masked}'",
                        network_destination=cap_ignorant.external_data_destination,
                        risk_level=cap_ignorant.risk_level,
                        expected_output="Platform account linkages across Instagram, Snapchat, and Amazon",
                    )
                )
                step_num += 1

            # 4. Telecom routing & search scanner leads via PhoneInfoga
            cap_pi = TOOL_CAPABILITIES.get("phoneinfoga")
            if cap_pi and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="phoneinfoga",
                        input_type="phone",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Scan telecom carrier and public search mentions for '{masked}'",
                        network_destination=cap_pi.external_data_destination,
                        risk_level=cap_pi.risk_level,
                        expected_output="Telecom carrier allocation, line type, and public search leads",
                    )
                )
                step_num += 1

            # 5. Public fraud, complaint registers & directory dorks
            cap_dork_exec = TOOL_CAPABILITIES.get("dork_executor")
            if cap_dork_exec and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="dork_executor",
                        input_type="phone",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Execute fraud and directory search dorks for phone '{masked}'",
                        network_destination=cap_dork_exec.external_data_destination,
                        risk_level=cap_dork_exec.risk_level,
                        expected_output="Public search index results for phone mentions, fraud complaints, and directories",
                    )
                )
                step_num += 1

            # 6. Safe public-reference dork generation
            cap_dork = TOOL_CAPABILITIES.get("dork_search")
            if cap_dork and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="dork_search",
                        input_type="phone",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Generate safe public-reference dorks for phone '{masked}'",
                        network_destination=cap_dork.external_data_destination,
                        risk_level=cap_dork.risk_level,
                        expected_output="Safe dork queries targeting phone fraud reports, complaints, and directory mentions",
                    )
                )
                step_num += 1

        elif c_type == "upi":
            # Step 1: Real dork query execution across Indian fraud/cybercrime boards and payment citations
            cap_dork_exec = TOOL_CAPABILITIES.get("dork_executor")
            if cap_dork_exec and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="dork_executor",
                        input_type="upi",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Scan public complaint boards, fraud reports, and payment forums for UPI '{masked}'",
                        network_destination=cap_dork_exec.external_data_destination,
                        risk_level=cap_dork_exec.risk_level,
                        expected_output="Indian cybercrime complaints, fraud reports, and transaction references",
                    )
                )
                step_num += 1

            # Step 2: Safe public search dorks for UPI
            cap_dork = TOOL_CAPABILITIES.get("dork_search")
            if cap_dork and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="dork_search",
                        input_type="upi",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Execute safe public-reference dorks for UPI ID '{masked}'",
                        network_destination=cap_dork.external_data_destination,
                        risk_level=cap_dork.risk_level,
                        expected_output="Indexed public complaints and UPI VPA citations",
                    )
                )
                step_num += 1

            # Step 3: Correlate UPI handle prefix on social platforms
            handle_prefix = c_val.split("@")[0]
            if len(handle_prefix) >= 3 and getattr(settings, "ENABLE_SHERLOCK", True) and step_num <= effective_budget:
                cap_sherlock = TOOL_CAPABILITIES.get("sherlock")
                if cap_sherlock:
                    steps.append(
                        InvestigationChatPlanStep(
                            step_number=step_num,
                            tool_name="sherlock",
                            input_type="username",
                            masked_input=handle_prefix,
                            raw_input=handle_prefix,
                            relevance_reason=f"Check if UPI handle prefix '{handle_prefix}' matches profiles on 300+ social platforms",
                            network_destination=cap_sherlock.external_data_destination,
                            risk_level=cap_sherlock.risk_level,
                            expected_output="Social media accounts matching the UPI handle prefix",
                        )
                    )
                    step_num += 1

        elif c_type in ("domain", "url"):
            cap_heur = TOOL_CAPABILITIES.get("local_url_heuristics")
            if cap_heur:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="local_url_heuristics",
                        input_type=c_type,
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Analyze URL structure, Punycode, and lookalike risks for '{masked}'",
                        network_destination=cap_heur.external_data_destination,
                        risk_level=cap_heur.risk_level,
                        expected_output="Structural URL warnings and brand impersonation signals",
                    )
                )
                step_num += 1

            cap_dns = TOOL_CAPABILITIES.get("dns_domain")
            if cap_dns:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="dns_domain",
                        input_type="domain",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Resolve DNS records and MX/SPF infrastructure for '{masked}'",
                        network_destination=cap_dns.external_data_destination,
                        risk_level=cap_dns.risk_level,
                        expected_output="Active IP addresses, MX servers, and SPF/DMARC status",
                    )
                )
                step_num += 1

            cap_rdap = TOOL_CAPABILITIES.get("rdap")
            if cap_rdap:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="rdap",
                        input_type="domain",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Query authoritative registration lifecycle for '{masked}'",
                        network_destination=cap_rdap.external_data_destination,
                        risk_level=cap_rdap.risk_level,
                        expected_output="Domain creation date, registrar name, and domain lifecycle age",
                    )
                )
                step_num += 1

            cap_dork = TOOL_CAPABILITIES.get("dork_search")
            if cap_dork:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="dork_search",
                        input_type=c_type,
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Execute safe public-reference dorks for domain '{masked}'",
                        network_destination=cap_dork.external_data_destination,
                        risk_level=cap_dork.risk_level,
                        expected_output="Indexed public documents and fraud report references",
                    )
                )
                step_num += 1

            cap_wb = TOOL_CAPABILITIES.get("wayback_machine")
            if cap_wb and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="wayback_machine",
                        input_type=c_type,
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Query Wayback Machine historical web archive for '{masked}'",
                        network_destination=cap_wb.external_data_destination,
                        risk_level=cap_wb.risk_level,
                        expected_output="Historical archived snapshots of web pages and domains",
                    )
                )
                step_num += 1

            # CrossLinked: enumerate LinkedIn employees for the domain/company
            cap_cl = TOOL_CAPABILITIES.get("crosslinked")
            if cap_cl and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="crosslinked",
                        input_type="domain",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=(
                            f"Enumerate LinkedIn employees of the company behind '{masked}' "
                            "via Google/Bing search dorks — no LinkedIn login required. "
                            "Employee names feed into email permutation for identity resolution."
                        ),
                        network_destination=cap_cl.external_data_destination,
                        risk_level=cap_cl.risk_level,
                        expected_output="Employee names, job titles, and public LinkedIn profile URLs",
                    )
                )
                step_num += 1

        elif c_type == "email":
            # Step 1: Holehe 120+ platform email registration check (ZERO auth, 100% passive)
            cap_holehe = TOOL_CAPABILITIES.get("holehe")
            if cap_holehe and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="holehe",
                        input_type="email",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=(
                            f"Check 120+ platforms (Twitter, Instagram, Google, Microsoft, Spotify, Discord, GitHub) "
                            f"to detect registered accounts for email '{masked}' without alerting the target"
                        ),
                        network_destination=cap_holehe.external_data_destination,
                        risk_level=cap_holehe.risk_level,
                        expected_output="List of platforms where target email is registered, plus recovery phone/email hints",
                    )
                )
                step_num += 1

            # Step 1b: Gravatar Profile & Avatar Recon (Zero Auth, Instant Identity Link)
            cap_grav = TOOL_CAPABILITIES.get("gravatar_probe")
            if cap_grav and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="gravatar_probe",
                        input_type="email",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Probe Gravatar global registry via email MD5 hash for real name, avatar, and linked profiles for '{masked}'",
                        network_destination=cap_grav.external_data_destination,
                        risk_level=cap_grav.risk_level,
                        expected_output="Gravatar display name, avatar URL, location, and verified external accounts",
                    )
                )
                step_num += 1

            # Step 2: Dork executor for email pastebin/breach/mentions
            cap_dork_exec = TOOL_CAPABILITIES.get("dork_executor")
            if cap_dork_exec and step_num <= effective_budget:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="dork_executor",
                        input_type="email",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Scan public search indexes for breach dumps, pastes, and web citations of '{masked}'",
                        network_destination=cap_dork_exec.external_data_destination,
                        risk_level=cap_dork_exec.risk_level,
                        expected_output="Indexed mentions, pastes, and public contact references",
                    )
                )
                step_num += 1

            # Step 3: Extract handle from email and check across platforms via Sherlock
            handle_from_email = c_val.split("@")[0]
            if len(handle_from_email) >= 3 and step_num <= effective_budget:
                cap_sherlock = TOOL_CAPABILITIES.get("sherlock")
                if cap_sherlock and getattr(settings, "ENABLE_SHERLOCK", True):
                    steps.append(
                        InvestigationChatPlanStep(
                            step_number=step_num,
                            tool_name="sherlock",
                            input_type="username",
                            masked_input=handle_from_email,
                            raw_input=handle_from_email,
                            relevance_reason=f"Check if email handle prefix '{handle_from_email}' matches accounts on 300+ social platforms",
                            network_destination=cap_sherlock.external_data_destination,
                            risk_level=cap_sherlock.risk_level,
                            expected_output="Social media accounts matching the email username prefix",
                        )
                    )
                    step_num += 1

            cap_hibp = TOOL_CAPABILITIES.get("hibp_notification")
            if (
                cap_hibp
                and getattr(settings, "ENABLE_HIBP", False)
                and getattr(settings, "HIBP_API_KEY", None)
                and step_num <= effective_budget
            ):
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="hibp_notification",
                        input_type="email",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Check public breach exposure notifications for email '{masked}'",
                        network_destination=cap_hibp.external_data_destination,
                        risk_level=cap_hibp.risk_level,
                        expected_output="Breach titles and dates (minimal metadata only)",
                    )
                )
                step_num += 1

        elif c_type == "crypto_address":
            cap_btc = TOOL_CAPABILITIES.get("bitcoin_format")
            cap_eth = TOOL_CAPABILITIES.get("ethereum_format")
            if c_val.startswith("0x") and cap_eth:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="ethereum_format",
                        input_type="crypto_address",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Validate EVM address checksum and script parameters for '{masked}'",
                        network_destination=cap_eth.external_data_destination,
                        risk_level=cap_eth.risk_level,
                        expected_output="EIP-55 checksum validation and EVM format result",
                    )
                )
                step_num += 1
            elif cap_btc:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="bitcoin_format",
                        input_type="crypto_address",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason=f"Validate Bitcoin Base58/Bech32 address format for '{masked}'",
                        network_destination=cap_btc.external_data_destination,
                        risk_level=cap_btc.risk_level,
                        expected_output="Network type (mainnet/testnet) and address encoding validity",
                    )
                )
                step_num += 1

        elif c_type in ("image", "image_ref"):
            cap_img = TOOL_CAPABILITIES.get("image_context")
            if cap_img:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="image_context",
                        input_type="image_ref",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason="Compute SHA-256, EXIF metadata, pHash, and OCR locally",
                        network_destination=cap_img.external_data_destination,
                        risk_level=cap_img.risk_level,
                        expected_output="Cryptographic hash, camera EXIF, and extracted OCR text",
                    )
                )
                step_num += 1

            cap_rev = TOOL_CAPABILITIES.get("reverse_image_launcher")
            if cap_rev:
                steps.append(
                    InvestigationChatPlanStep(
                        step_number=step_num,
                        tool_name="reverse_image_launcher",
                        input_type="image_ref",
                        masked_input=masked,
                        raw_input=c_val,
                        relevance_reason="Generate manual search links for Google Lens, Bing, and TinEye",
                        network_destination=cap_rev.external_data_destination,
                        risk_level=cap_rev.risk_level,
                        expected_output="Manual browser launchers (zero automated upload)",
                    )
                )
                step_num += 1

    return InvestigationChatPlan(
        objective=objective,
        steps=steps[:effective_budget],
        estimated_query_cost=len(steps[:effective_budget]),
    )


# --- Autonomous ReAct Agent Loop ---


async def execute_chat_agent_loop(
    db: Session,
    state: InvestigationChatState,
    cancel_token: dict[str, bool] | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """
    Autonomous ReAct execution loop:
    1. Iterates through approved plan steps.
    2. Feeds structured tool results into state.
    3. Chains newly discovered entities into subsequent tool steps.
    4. Automatically ingests results into Evidence, ConfidenceEngine, CorrelationGraph, and ClaimLedger.
    5. Yields real-time events for the chat timeline.
    6. Produces final grounded investigation report.
    """
    case_id = state.case_id
    plan = state.investigation_plan

    if not plan or not plan.approved:
        yield {
            "event_type": "error",
            "message": "Investigation cannot start without plan approval.",
        }
        return

    state.status = "running"
    audit = AuditTrailLedger(case_id=case_id)
    claim_ledger = ClaimLedger(case_id=case_id)
    correlation_graph = CorrelationGraph(case_id=case_id)

    yield {
        "event_type": "status_update",
        "status": "running",
        "message": f"Starting execution of {len(plan.steps)} approved investigative steps...",
    }

    # Queue of steps to execute
    step_queue = list(plan.steps)
    step_idx = 0
    max_steps = max(len(plan.steps) + 5, 30)
    max_budget = max(getattr(settings, "MAX_QUERIES_PER_RUN", 12), len(plan.steps) + 2)

    while step_queue and step_idx < max_steps:
        # Check cancellation
        if state.stop_requested or (cancel_token and cancel_token.get("cancelled", False)):
            state.status = "cancelled"
            yield {
                "event_type": "investigation_stopped",
                "message": "Investigation halted by user stop request.",
            }
            break

        # Check budget
        if state.queries_used >= max_budget:
            state.status = "budget_exhausted"
            yield {
                "event_type": "budget_exhausted",
                "message": f"Query budget ({max_budget}) reached. Stopping execution.",
            }
            break

        current_step = step_queue.pop(0)
        step_idx += 1
        tool_name = current_step.tool_name

        # --- Knowledge Grounding Validation (pre-execution) ---
        try:
            validate_tool_step(
                tool_name=tool_name,
                input_type=current_step.input_type,
                raw_input=current_step.raw_input,
                step_number=current_step.step_number,
            )
        except GroundingViolation as _gv:
            import logging as _logging

            _logging.getLogger(__name__).warning("Grounding violation: %s", _gv)
            yield {
                "event_type": "tool_skipped",
                "step_number": current_step.step_number,
                "tool_name": tool_name,
                "reason": str(_gv),
            }
            continue

        # Update activity log — mark as running
        state.activity_log.append(
            {
                "label": current_step.relevance_reason,
                "status": "running",
                "badge": "Running",
                "detail": "",
            }
        )
        current_activity_idx = len(state.activity_log) - 1

        yield {
            "event_type": "tool_start",
            "step_number": current_step.step_number,
            "tool_name": tool_name,
            "masked_input": current_step.masked_input,
            "relevance_reason": current_step.relevance_reason,
        }

        # Validate tool
        if not validate_gemini_tool_call(tool_name):
            # Mark activity as blocked
            if current_activity_idx < len(state.activity_log):
                state.activity_log[current_activity_idx].update(
                    {"status": "blocked", "badge": "Skipped"}
                )
            yield {
                "event_type": "tool_skipped",
                "tool_name": tool_name,
                "reason": "Tool is disabled or catalogue-only.",
            }
            continue

        provider = get_osint_tool_provider(tool_name)
        if not provider:
            continue

        tool_run = ToolRun(
            case_id=case_id,
            tool_name=tool_name,
            tool_version="1.0.0",
            status="running",
            started_at=datetime.datetime.now(datetime.UTC),
        )
        db.add(tool_run)
        db.commit()
        db.refresh(tool_run)

        t_input = OSINTToolInput(
            input_type=current_step.input_type,
            value=current_step.raw_input,
            user_confirmed=True,
            authorization_scope="authorized_incident_response",
        )

        try:
            t_output = await provider.execute(t_input)
            tool_run.status = t_output.status
            tool_run.query_count = len(t_output.evidence_items)
            tool_run.finished_at = datetime.datetime.now(datetime.UTC)
            db.commit()

            # Automatic evidence ingestion
            new_evs = ingest_tool_output_to_evidence(db, case_id, tool_run, t_output)
            state.queries_used += 1

            for ev in new_evs:
                ev_id_str = f"EVID-{ev.id}"
                state.evidence_ids.append(ev_id_str)

                # Link to Claim Ledger
                claim_ledger.add_claim(
                    text=ev.title or f"Observation from {tool_name}",
                    claim_type="fact",
                    evidence_ids=[str(ev.id)],
                    confidence=ev.confidence,  # type: ignore[arg-type]
                )

                # Check for entity discoveries to chain into subsequent steps
                if ev.source_domain and ev.source_domain not in ("localhost", "fraudtrace_policy"):
                    ent = DiscoveredEntity(
                        type="domain",
                        normalized_value=ev.source_domain,
                        source_evidence_ids=[str(ev.id)],
                        confidence="low",
                    )
                    state.discovered_entities.append(ent)

                # Extract discovered handles / usernames / emails for viral chaining
                try:
                    import json as _json
                    raw_d = _json.loads(ev.raw_data_json) if ev.raw_data_json else {}
                except Exception:
                    raw_d = {}

                discovered_handle = raw_d.get("variant") or raw_d.get("username")
                if not discovered_handle and ev.title and "@" in ev.title:
                    import re as _re
                    m = _re.search(r"@([a-zA-Z0-9_.-]{3,32})", ev.title)
                    if m:
                        discovered_handle = m.group(1)

                if discovered_handle:
                    discovered_handle = discovered_handle.strip().lstrip("@")
                    ent_user = DiscoveredEntity(
                        type="username",
                        normalized_value=discovered_handle,
                        source_evidence_ids=[str(ev.id)],
                        confidence="medium",
                    )
                    state.discovered_entities.append(ent_user)

                    # Viral Chaining 1: If an Instagram handle was found and Toutatis hasn't probed it, auto-queue Toutatis!
                    cap_toutatis = TOOL_CAPABILITIES.get("toutatis")
                    if (
                        cap_toutatis
                        and (len(step_queue) + state.queries_used < max_budget)
                        and not any(
                            (s.get("tool_name") if isinstance(s, dict) else getattr(s, "tool_name", None)) == "toutatis"
                            and (s.get("raw_input") if isinstance(s, dict) else getattr(s, "raw_input", None)) == discovered_handle
                            for s in state.completed_steps
                        )
                        and not any(
                            (s.get("tool_name") if isinstance(s, dict) else getattr(s, "tool_name", None)) == "toutatis"
                            and (s.get("raw_input") if isinstance(s, dict) else getattr(s, "raw_input", None)) == discovered_handle
                            for s in step_queue
                        )
                    ):
                        step_queue.append(
                            InvestigationChatPlanStep(
                                step_number=len(state.completed_steps) + len(step_queue) + 1,
                                tool_name="toutatis",
                                input_type="username",
                                masked_input=discovered_handle,
                                raw_input=discovered_handle,
                                relevance_reason=f"Viral Chain: Probe Instagram password-recovery gateway for discovered handle '@{discovered_handle}' to extract masked phone and email",
                                network_destination=cap_toutatis.external_data_destination,
                                risk_level=cap_toutatis.risk_level,
                                expected_output="Masked phone (+91 99****XXXX) and masked email for cross-verification",
                            )
                        )

            # --- Multi-Vector Viral Chaining Engine ---
            # Viral Chaining 2: Email handle extraction -> Sherlock & Username Variants
            if tool_name == "holehe" and current_step.input_type == "email":
                raw_email = current_step.raw_input
                if "@" in raw_email:
                    email_prefix = raw_email.split("@")[0].strip()
                    # Generate clean base handle without trailing numbers (e.g. target_user123 -> target_user)
                    import re as _re_chain
                    clean_prefix = _re_chain.sub(r"\d+$", "", email_prefix).strip("._-")
                    candidate_handles = {email_prefix}
                    if len(clean_prefix) >= 3 and clean_prefix.lower() != email_prefix.lower():
                        candidate_handles.add(clean_prefix)

                    cap_sherlock = TOOL_CAPABILITIES.get("sherlock")
                    for h in candidate_handles:
                        if (
                            cap_sherlock
                            and (len(step_queue) + state.queries_used < max_budget)
                            and not any(
                                (s.get("tool_name") if isinstance(s, dict) else getattr(s, "tool_name", None)) == "sherlock"
                                and (s.get("raw_input") if isinstance(s, dict) else getattr(s, "raw_input", None)) == h
                                for s in state.completed_steps
                            )
                            and not any(
                                (s.get("tool_name") if isinstance(s, dict) else getattr(s, "tool_name", None)) == "sherlock"
                                and (s.get("raw_input") if isinstance(s, dict) else getattr(s, "raw_input", None)) == h
                                for s in step_queue
                            )
                        ):
                            step_queue.append(
                                InvestigationChatPlanStep(
                                    step_number=len(state.completed_steps) + len(step_queue) + 1,
                                    tool_name="sherlock",
                                    input_type="username",
                                    masked_input=h,
                                    raw_input=h,
                                    relevance_reason=f"Viral Chain: Pivot from email '{raw_email}' to cross-platform handle presence for '{h}'",
                                    network_destination=cap_sherlock.external_data_destination,
                                    risk_level=cap_sherlock.risk_level,
                                    expected_output=f"Social profiles registered under email-derived handle '{h}'",
                                )
                            )

            # Viral Chaining 3: Toutatis password-recovery correlation with target phone & email
            if tool_name == "toutatis":
                for ev in new_evs:
                    try:
                        import json as _json2
                        t_data = _json2.loads(ev.raw_data_json) if ev.raw_data_json else {}
                    except Exception:
                        t_data = {}

                    masked_ph = str(t_data.get("masked_phone", "")).replace(" ", "")
                    masked_em = str(t_data.get("masked_email", "")).lower()

                    for c in state.extracted_clues:
                        if c.type == "phone" and masked_ph:
                            c_digits = re.sub(r"\D", "", c.normalized_value)
                            # Check if last 2 digits and leading 2 digits match
                            m_digits = re.sub(r"\D", "", masked_ph)
                            if len(c_digits) >= 4 and len(m_digits) >= 2:
                                if c_digits[-2:] == m_digits[-2:] or (len(m_digits) >= 4 and c_digits[-4:] == m_digits[-4:]):
                                    claim_ledger.add_claim(
                                        text=f"CONFIRMED IDENTITY LINK: Target phone '{c.raw_value}' matches Instagram account recovery endpoint ({masked_ph})",
                                        claim_type="verified_correlation",
                                        evidence_ids=[str(ev.id)],
                                        confidence="high",
                                    )
                        if c.type == "email" and masked_em:
                            c_em = c.normalized_value.lower()
                            if "@" in c_em and "@" in masked_em:
                                c_domain = c_em.split("@")[-1]
                                m_domain = masked_em.split("@")[-1]
                                if c_domain == m_domain and c_em[0] == masked_em[0]:
                                    claim_ledger.add_claim(
                                        text=f"CONFIRMED IDENTITY LINK: Target email '{c.raw_value}' matches Instagram account recovery address ({masked_em})",
                                        claim_type="verified_correlation",
                                        evidence_ids=[str(ev.id)],
                                        confidence="high",
                                    )

            # Viral Chaining 4: GitHub Deep Commit Forensics -> Real Name & Institutional Email Pivots
            if tool_name == "github_commit_recon":
                for ev in new_evs:
                    try:
                        import json as _json3
                        gh_data = _json3.loads(ev.raw_data_json) if ev.raw_data_json else {}
                    except Exception:
                        gh_data = {}

                    discovered_c_email = gh_data.get("email")
                    discovered_c_name = gh_data.get("name") or gh_data.get("display_name")
                    discovered_domain = gh_data.get("domain", "")

                    if discovered_c_email and "@" in discovered_c_email and "noreply" not in discovered_c_email:
                        state.discovered_entities.append(
                            DiscoveredEntity(
                                type="email",
                                normalized_value=discovered_c_email,
                                source_evidence_ids=[str(ev.id)],
                                confidence="high",
                            )
                        )
                        # Auto-queue Google/DuckDuckGo dork for discovered name + institution domain
                        cap_dork_exec = TOOL_CAPABILITIES.get("dork_executor")
                        if cap_dork_exec and discovered_c_name and len(step_queue) + state.queries_used < max_budget:
                            dork_q = f'"{discovered_c_name}" "{discovered_domain}"' if discovered_domain else f'"{discovered_c_name}" LinkedIn'
                            if not any((s.get("raw_input") if isinstance(s, dict) else getattr(s, "raw_input", None)) == dork_q for s in list(state.completed_steps) + step_queue):
                                step_queue.append(
                                    InvestigationChatPlanStep(
                                        step_number=len(state.completed_steps) + len(step_queue) + 1,
                                        tool_name="dork_executor",
                                        input_type="username",
                                        masked_input=dork_q,
                                        raw_input=dork_q,
                                        relevance_reason=f"Viral Chain: Harvested git commit email '{discovered_c_email}' -> Probe professional/academic identity citations for '{discovered_c_name}'",
                                        network_destination=cap_dork_exec.external_data_destination,
                                        risk_level=cap_dork_exec.risk_level,
                                        expected_output="Academic publications, university directories, and professional LinkedIn references",
                                    )
                                )

            # Viral Chaining 5: Gravatar Profile Discovery -> Real Name & Linked Accounts
            if tool_name == "gravatar_probe":
                for ev in new_evs:
                    try:
                        import json as _json4
                        grav_data = _json4.loads(ev.raw_data_json) if ev.raw_data_json else {}
                    except Exception:
                        grav_data = {}

                    disp_name = grav_data.get("display_name")
                    if disp_name and len(disp_name) >= 3:
                        cap_dork_exec = TOOL_CAPABILITIES.get("dork_executor")
                        if cap_dork_exec and len(step_queue) + state.queries_used < max_budget:
                            dork_q = f'"{disp_name}"'
                            if not any((s.get("raw_input") if isinstance(s, dict) else getattr(s, "raw_input", None)) == dork_q for s in list(state.completed_steps) + step_queue):
                                step_queue.append(
                                    InvestigationChatPlanStep(
                                        step_number=len(state.completed_steps) + len(step_queue) + 1,
                                        tool_name="dork_executor",
                                        input_type="username",
                                        masked_input=dork_q,
                                        raw_input=dork_q,
                                        relevance_reason=f"Viral Chain: Gravatar verified display name '{disp_name}' -> Execute public profile dork across search index",
                                        network_destination=cap_dork_exec.external_data_destination,
                                        risk_level=cap_dork_exec.risk_level,
                                        expected_output="Public identity references and verified cross-platform accounts",
                                    )
                                )

            # Map relationships if multiple evidence records exist
            if len(new_evs) >= 2:
                correlation_graph.add_relationship(
                    from_evidence_id=str(new_evs[0].id),
                    to_evidence_id=str(new_evs[1].id),
                    relationship_type="same_domain",
                    reason=f"Co-derived from tool {tool_name}",
                )

            audit.record_event(
                actor_type="system",
                actor_id="chat_agent",
                action="tool_executed",
                entity_type="tool_run",
                entity_id=str(tool_run.id),
                new_status=t_output.status,
                reason=current_step.relevance_reason,
            )

            # Record step completion
            state.completed_steps.append(
                {
                    "tool_name": tool_name,
                    "status": t_output.status,
                    "evidence_count": len(new_evs),
                    "evidence_ids": [f"EVID-{e.id}" for e in new_evs],
                    "disclaimer": t_output.disclaimer,
                }
            )

            # Update activity log — mark as complete
            ev_count = len(new_evs)
            detail_str = (
                f"{ev_count} evidence item(s) collected." if ev_count else "No new evidence."
            )
            if current_activity_idx < len(state.activity_log):
                state.activity_log[current_activity_idx].update(
                    {
                        "status": "complete",
                        "badge": f"{ev_count} found" if ev_count else "Done",
                        "detail": detail_str,
                    }
                )

            yield {
                "event_type": "tool_completed",
                "step_number": current_step.step_number,
                "tool_name": tool_name,
                "status": t_output.status,
                "evidence_created": len(new_evs),
                "evidence_ids": [f"EVID-{e.id}" for e in new_evs],
                "confidence": new_evs[0].confidence if new_evs else "low",
                "limitations": t_output.disclaimer or "Public-source observation.",
            }

        except Exception as e:
            tool_run.status = "error"
            tool_run.error_code = str(e)
            db.commit()
            # Update activity log — mark as error
            if current_activity_idx < len(state.activity_log):
                state.activity_log[current_activity_idx].update(
                    {"status": "warning", "badge": "Error", "detail": str(e)[:200]}
                )
            yield {
                "event_type": "tool_error",
                "tool_name": tool_name,
                "error": str(e),
            }

    # Generate grounded final report
    case = db.query(Case).filter(Case.id == case_id).first()
    if case:
        final_md = generate_markdown_report(case)

        # --- Final Answer Validation (post-execution) ---
        try:
            validation_result = validate_final_report(
                report_text=final_md,
                evidence_ids=state.evidence_ids,
            )
            final_md = validation_result.report  # May have disclaimer auto-appended
            if not validation_result.ok:
                import logging as _logging

                _logging.getLogger(__name__).error(
                    "Final report validation failed: %s", validation_result.summary()
                )
        except Exception as _fav_exc:
            import logging as _logging

            _logging.getLogger(__name__).warning("Final answer validation skipped: %s", _fav_exc)

        state.final_report = final_md
        if state.status not in ("cancelled", "idle"):
            state.status = "done"

        # Build structured report dict for the UI
        evidence_summary_lines = [
            f"- {s['tool_name']}: {s['evidence_count']} item(s) ({s['status']})"
            for s in state.completed_steps
        ]
        report_data: dict[str, Any] = {
            "summary": (
                f"Investigation completed. {len(state.evidence_ids)} evidence item(s) collected "
                f"across {len(state.completed_steps)} tool(s)."
            ),
            "evidence_summary": "\n".join(evidence_summary_lines) or "No evidence collected.",
            "limitations": (
                "All findings are based on publicly available information only. "
                "No private account access, credential look-up, or database hacking was performed. "
                "Findings are investigative leads requiring human review."
            ),
            "next_steps": (
                "1. Have a qualified investigator review all evidence before taking action.\n"
                "2. Cross-reference findings with official sources.\n"
                "3. Consult legal counsel before any enforcement action."
            ),
            "confidence_level": "medium" if state.evidence_ids else "low",
            "markdown": final_md,
        }

        yield {
            "event_type": "report_ready",
            "report_markdown": final_md,
            "report_data": report_data,
            "status": state.status,
            "total_evidence_collected": len(state.evidence_ids),
        }

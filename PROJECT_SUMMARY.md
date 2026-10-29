# FraudTrace OSINT Agent — Complete Project Summary

> **Last Updated:** September 2026
> **Author:** Naman Sethi (Lead Engineer)
> **Stack:** Python 3.11+ · FastAPI · SQLAlchemy 2.0 · Pydantic v2 · SQLite (primary) · MongoDB (optional) · Jinja2 · Google Gemini LLM · Docker

---

## Table of Contents

1. [What Is This Project?](#1-what-is-this-project)
2. [High-Level Architecture](#2-high-level-architecture)
3. [Project Directory Structure](#3-project-directory-structure)
4. [Technology Stack & Dependencies](#4-technology-stack--dependencies)
5. [Database Layer](#5-database-layer)
6. [Configuration & Environment](#6-configuration--environment)
7. [REST API Endpoints](#7-rest-api-endpoints)
8. [Conversational Chat Agent](#8-conversational-chat-agent)
9. [OSINT Tool Adapters (35 Adapters)](#9-osint-tool-adapters-35-adapters)
10. [Tool Catalogue System](#10-tool-catalogue-system)
11. [Dork Search Engine](#11-dork-search-engine)
12. [Knowledge Base & Retrieval (RAG)](#12-knowledge-base--retrieval-rag)
13. [Investigation Orchestrator](#13-investigation-orchestrator)
14. [Evidence Pipeline](#14-evidence-pipeline)
15. [Confidence Engine](#15-confidence-engine)
16. [Correlation Graph](#16-correlation-graph)
17. [Claim Ledger](#17-claim-ledger)
18. [Report Exporter](#18-report-exporter)
19. [Safety, Security & Privacy Systems](#19-safety-security--privacy-systems)
20. [Server-Rendered Web UI](#20-server-rendered-web-ui)
21. [Docker & Deployment](#21-docker--deployment)
22. [Test Suite](#22-test-suite)
23. [Documentation Library](#23-documentation-library)
24. [What Is NOT Built Yet / Limitations](#24-what-is-not-built-yet--limitations)

---

## 1. What Is This Project?

**FraudTrace OSINT Agent** (also internally called **OsintGpt**) is a defensive, public-source online fraud investigation assistant. It helps law enforcement, victim assistance teams, and certified fraud examiners investigate online fraud cases using **only publicly available data** — never private, scraped, or illegally obtained information.

### Core Philosophy

- **No scraping, no login automation, no fake accounts.** Every external data source is accessed through legitimate, public-facing APIs or manually generated search links.
- **Human-in-the-loop at every step.** The AI proposes an investigation plan; the human must explicitly approve it before any external API calls are made.
- **Explainable evidence chain.** Every piece of data is tagged with its source, confidence level, tool provenance, and timestamp. Nothing is presented as "fact" without justification.
- **Privacy-first.** Passwords, session tokens, OTPs, and private data are rejected at input. Breach data shows only exposure notifications, never actual passwords. Evidence has retention windows and can be deleted.

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        USER INTERFACE LAYER                         │
│   Jinja2 HTML Templates (Welcome, Dashboard, Case Detail, Chat,    │
│   Help, Catalogue)  +  Static CSS/JS Chat Interface                │
└────────────────────────┬────────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────────────┐
│                       FASTAPI APPLICATION                           │
│                                                                     │
│  ┌──────────────┐  ┌──────────────────┐  ┌───────────────────────┐ │
│  │ REST API     │  │ Chat / Convers.  │  │ HTML Page Routes     │ │
│  │ /api/*       │  │ /api/chat/*      │  │ /, /dashboard, etc.  │ │
│  └──────┬───────┘  └────────┬─────────┘  └───────────┬───────────┘ │
│         │                   │                         │             │
│  ┌──────▼───────────────────▼─────────────────────────▼───────────┐ │
│  │                    CORE ENGINE LAYER                            │ │
│  │                                                                │ │
│  │  Chat Agent Engine   ←→  Orchestrator  ←→  Tool Registry      │ │
│  │       ↓                       ↓                  ↓             │ │
│  │  Clue Extraction      Plan Approval       35 OSINT Adapters   │ │
│  │  Dynamic Planning     Budget Enforce      Search Providers    │ │
│  │  ReAct Loop           Cancel/Stop         Dork Engine         │ │
│  │       ↓                       ↓                  ↓             │ │
│  │  Evidence Ingest  ←→  Confidence Engine  ←→  Correlation Graph│ │
│  │       ↓                       ↓                  ↓             │ │
│  │  Claim Ledger     ←→  Final Answer Validator                  │ │
│  │       ↓                                                       │ │
│  │  Report Exporter (Markdown / JSON)                            │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                    SAFETY & POLICY LAYER                       │ │
│  │  SSRF Protection · Sensitive Data Policy · URL Validation     │ │
│  │  Domain Validation · Crypto Validation · Geo Validation       │ │
│  │  Social Correlation Safety · Prompt Injection Defense          │ │
│  │  Knowledge Grounding Validator · Secure Logging (Redaction)   │ │
│  │  Source Trust Policy · Confidence Caps · Evidence Policy       │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                    PERSISTENCE LAYER                           │ │
│  │  SQLAlchemy 2.0 ORM (SQLite primary)                          │ │
│  │  MongoDB (optional, for conversations/evidence/audit)         │ │
│  │  Knowledge Index DB (vector-like retrieval)                   │ │
│  │  OSINT Cache DB (TTL-based response caching)                  │ │
│  └────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3. Project Directory Structure

```
Osint_Gpt/
├── app/                              # Main application package
│   ├── __init__.py
│   ├── main.py                       # FastAPI app bootstrap + HTML page routes
│   ├── config.py                     # Pydantic Settings (100+ env vars)
│   ├── db.py                         # SQLAlchemy engine, session factory, init_db()
│   ├── models.py                     # ORM models: Case, TargetInput, ToolRun, Evidence, Relationship, AuditLog
│   ├── schemas.py                    # Pydantic request/response schemas
│   │
│   ├── api/                          # REST API layer
│   │   ├── endpoints.py             # Case CRUD, investigation execution, evidence, reports (18+ endpoints)
│   │   └── chat.py                  # Conversational agent API: conversations, messages, plan approval, export
│   │
│   ├── core/                         # Core business logic & safety engines
│   │   ├── chat_agent.py            # 1000+ lines — ReAct agent loop, clue extraction, dynamic planning
│   │   ├── orchestrator.py          # Guided investigation planner with budget enforcement
│   │   ├── gemini_chat.py           # Google Gemini LLM integration (multi-model fallback)
│   │   ├── gemini_tools.py          # Gemini function-calling tool declarations
│   │   ├── confidence_engine.py     # Explainable confidence scoring
│   │   ├── correlation_graph.py     # Evidence relationship mapping (forbidden identity claims)
│   │   ├── claim_ledger.py          # Claim synthesis and tracking
│   │   ├── evidence_ingest.py       # Automatic evidence ingestion from tool outputs
│   │   ├── evidence_lifecycle.py    # Evidence retention/deletion lifecycle
│   │   ├── final_answer_validator.py # Validates reports before delivery
│   │   ├── audit_trail.py           # Immutable audit logging
│   │   ├── ssrf.py                  # SSRF protection (RFC 1918 blocking)
│   │   ├── secure_logging.py        # Structured logging with API key redaction
│   │   ├── sensitive_data_policy.py # Rejects passwords, OTPs, cookies, tokens
│   │   ├── sensitive_lookup_policy.py # Controls what can be looked up
│   │   ├── social_correlation.py    # Social profile cross-matching policy
│   │   ├── url_validation.py        # URL safety checks and normalization
│   │   ├── domain_validation.py     # Domain extraction & TLD validation
│   │   ├── crypto_validation.py     # Bitcoin & Ethereum address validation (38K bytes)
│   │   ├── geo_validation.py        # Geographic coordinate validation & safety
│   │   ├── dns_cache.py             # DNS query result caching
│   │   ├── safe_url_resolver.py     # Safe URL redirect following
│   │   └── knowledge_grounding_validator.py  # Prevents hallucinated tool steps
│   │
│   ├── tools/                        # Search providers & OSINT tool framework
│   │   ├── base.py                  # SearchProvider protocol & SearchResponse models
│   │   ├── manual_provider.py       # Generates clickable Google Search links (no API)
│   │   ├── mock_provider.py         # Deterministic fixture results for testing
│   │   ├── google_cse_provider.py   # Google Custom Search Engine adapter (with caching)
│   │   ├── osint_base.py            # OSINTToolProvider protocol & metadata schemas
│   │   ├── registry.py              # Central tool registry — maps 35 adapters by name
│   │   └── adapters/                # 35 individual OSINT tool adapters
│   │       ├── cache.py                        # TTL-based per-adapter response cache
│   │       ├── ipquery_adapter.py              # IP geolocation & threat detection
│   │       ├── hunter_adapter.py               # Email verification & domain search
│   │       ├── dns_domain_adapter.py           # DNS record lookup (A, AAAA, MX, TXT, NS, SOA, CNAME)
│   │       ├── rdap_adapter.py                 # WHOIS/RDAP domain registration lookup
│   │       ├── local_url_heuristics.py         # Offline URL pattern analysis
│   │       ├── hash_adapter.py                 # File hash computation (MD5, SHA1, SHA256)
│   │       ├── urlhaus_adapter.py              # Abuse.ch malware URL threat check
│   │       ├── bitcoin_format_adapter.py       # Bitcoin address format validation (P2PKH, P2SH, Bech32)
│   │       ├── ethereum_format_adapter.py      # Ethereum/EVM address & checksum validation
│   │       ├── blockstream_esplora_adapter.py  # Bitcoin blockchain explorer (public API)
│   │       ├── crypto_format_base.py           # Shared crypto validation base
│   │       ├── crypto_abuse_reports_adapter.py # Crypto abuse report format
│   │       ├── blockchain_explorer_adapter.py  # Blockchain explorer base
│   │       ├── phone_phonenumbers_adapter.py   # Offline phone number parsing (libphonenumber)
│   │       ├── libphonenumber_adapter.py       # Python phonenumbers library adapter
│   │       ├── abstract_phone_adapter.py       # Abstract API phone validation
│   │       ├── numverify_adapter.py            # Numverify API phone validation
│   │       ├── numlookup_adapter.py            # Numlookup API phone validation
│   │       ├── veriphone_adapter.py            # Veriphone API phone validation
│   │       ├── exiftool_adapter.py             # EXIF metadata extraction from images
│   │       ├── imagehash_adapter.py            # Perceptual image hashing (pHash, dHash)
│   │       ├── tesseract_adapter.py            # OCR text extraction from images
│   │       ├── face_quality_adapter.py         # Face detection quality metrics (no recognition)
│   │       ├── image_context_adapter.py        # Combined image context aggregation
│   │       ├── reverse_image_launcher.py       # Generates manual reverse image search links
│   │       ├── nominatim_adapter.py            # OpenStreetMap geocoding/reverse geocoding
│   │       ├── map_links_adapter.py            # Generate Google/OSM map links from coordinates
│   │       ├── geo_base.py                     # Geographic utility functions
│   │       ├── networkx_graph_adapter.py       # Graph visualization with NetworkX
│   │       ├── sherlock_adapter.py             # Username across social media platforms
│   │       ├── hibp_notification_adapter.py    # Have I Been Pwned breach notifications
│   │       ├── safe_dork_search_adapter.py     # Google dork query builder (safe mode)
│   │       ├── social_base.py                  # Social platform adapter base
│   │       └── url_threat_base.py              # URL threat intelligence base
│   │
│   ├── dorks/                        # Google Dork Knowledge Base & Query Engine
│   │   ├── __init__.py              # Package exports
│   │   ├── models.py               # DorkTemplate, DorkQuery, DorkResult Pydantic models
│   │   ├── dork_catalogue.py       # Curated dork template collection
│   │   ├── dork_classifier.py      # Classifies input clues to select relevant dork templates
│   │   ├── dork_parser.py          # Parses and validates Google dork syntax
│   │   ├── dork_safety.py          # Safety filters — blocks PII-exposing or illegal dorks
│   │   ├── query_planner.py        # Builds multi-step dork investigation plans
│   │   ├── link_extractor.py       # Extracts structured links from dork results
│   │   ├── provenance.py           # Tracks dork query provenance chain
│   │   ├── repository_ingester.py  # Loads dork templates from knowledge base
│   │   └── live_smoke_test.py      # Controlled live dork validation (disabled by default)
│   │
│   ├── catalogue/                    # Master OSINT Tool Catalogue
│   │   ├── __init__.py
│   │   └── tool_catalogue.py       # 2273 lines — 100+ tool entries with structured metadata
│   │
│   ├── knowledge/                    # RAG Knowledge Base & Retrieval System
│   │   ├── __init__.py
│   │   ├── __main__.py             # CLI for building & querying knowledge index
│   │   ├── loader.py               # Loads markdown knowledge files
│   │   ├── chunker.py              # Splits documents into retrievable chunks
│   │   ├── index.py                # Builds and queries keyword-based retrieval index
│   │   ├── retriever.py            # Context retrieval for LLM grounding
│   │   ├── metadata.py             # Knowledge document metadata tracking
│   │   ├── schemas.py              # Knowledge chunk Pydantic models
│   │   └── validator.py            # Validates knowledge base integrity
│   │
│   ├── normalizers/                  # Input Normalization
│   │   └── username.py             # Username/email/phone/UPI extraction & variant generation
│   │
│   ├── classifiers/                  # Content Classifiers
│   │   └── instagram.py            # Instagram URL shape classifier (profile, post, reel, story)
│   │
│   ├── evidence/                     # Evidence Storage & Deduplication
│   │   ├── deduplicator.py         # URL canonicalization & content hashing
│   │   └── store.py                # Evidence CRUD, verification, rejection, audit logging
│   │
│   ├── reports/                      # Report Generation
│   │   └── exporter.py             # Markdown & JSON report generation with disclaimers
│   │
│   ├── storage/                      # Persistence Abstraction Layer
│   │   ├── mongodb.py              # MongoDB client with graceful fallback
│   │   └── repositories/           # Repository pattern implementations
│   │       ├── audit_repository.py          # Audit log persistence
│   │       ├── conversation_repository.py   # Conversation state persistence
│   │       ├── evidence_repository.py       # Evidence persistence
│   │       ├── investigation_repository.py  # Investigation state persistence
│   │       ├── message_repository.py        # Chat message persistence
│   │       └── tool_run_repository.py       # Tool run persistence
│   │
│   ├── templates/                    # Jinja2 HTML Templates
│   │   ├── base.html               # Base layout (dark theme, responsive navbar)
│   │   ├── welcome.html            # Consent & authorization gate
│   │   ├── dashboard.html          # Case listing dashboard
│   │   ├── new_case.html           # Create new investigation case form
│   │   ├── case_detail.html        # Full case view with evidence, tools, manual queries
│   │   ├── chat.html               # Conversational investigation interface
│   │   ├── catalogue.html          # OSINT tool catalogue browser
│   │   └── help.html               # Help & methodology documentation
│   │
│   └── static/                       # Frontend Assets
│       ├── css/chat.css            # Chat interface styling (17KB)
│       └── js/chat.js              # Chat interface JavaScript (25KB)
│
├── knowledge/                        # Knowledge Base Content (Markdown Files)
│   ├── system/                      # System-level policies
│   │   ├── safety-policy.md        # Master safety rules
│   │   ├── privacy-policy.md       # Data privacy constraints
│   │   ├── evidence-policy.md      # Evidence handling rules
│   │   ├── confidence-policy.md    # Confidence scoring rules
│   │   ├── source-trust-policy.md  # Source reliability tiers
│   │   ├── chain-policy.md         # Investigation chaining rules
│   │   ├── tool-selection-policy.md # Which tool to use when
│   │   └── output-schema.md        # Output formatting schema
│   ├── dorks/                       # Dork template libraries
│   │   ├── username-templates.md
│   │   ├── domain-templates.md
│   │   ├── display-name-templates.md
│   │   └── blocked-policy.md
│   ├── methodologies/               # Per-clue-type investigation playbooks
│   │   ├── username.md, email.md, phone.md, domain.md, image.md
│   │   ├── crypto.md, upi.md, url.md, display-name.md
│   │   └── multi-clue.md
│   └── tools/                       # Tool-specific usage documentation
│       ├── dns-domain.md, rdap.md, sherlock.md, hibp.md
│       ├── hunter-email.md, ipquery.md, urlhaus.md
│       ├── crypto-chain.md, geo-tools.md, phone-validators.md
│       ├── image-analysis.md, dork-search.md
│       ├── local-forensics.md, url-heuristics.md
│
├── tests/                            # Comprehensive Test Suite
│   ├── conftest.py                  # Shared test fixtures (in-memory SQLite DB)
│   ├── test_api.py                  # REST API endpoint integration tests
│   ├── test_catalogue.py           # Tool catalogue validation tests
│   ├── test_classifier.py          # Instagram classifier tests
│   ├── test_deduplicator.py        # URL canonicalization tests
│   ├── test_google_cse_provider.py # Google CSE adapter tests
│   ├── test_logging.py             # Secret redaction tests
│   ├── test_normalizer.py          # Username/input normalizer tests
│   ├── test_osint_adapters.py      # Multi-adapter integration tests
│   ├── test_phase3_adapters.py     # Phase 3 adapter tests
│   ├── test_phone_adapters.py      # Phone validation adapter tests
│   ├── test_safety.py              # SSRF protection tests
│   ├── test_search_provider.py     # Mock/manual provider tests
│   ├── safety/                     # 15 dedicated safety test files
│   │   ├── test_breach_safety.py, test_chat_safety.py
│   │   ├── test_confidence_limits.py, test_crypto_security.py
│   │   ├── test_domain_scope.py, test_dork_safety_boundaries.py
│   │   ├── test_geo_safety.py, test_graph_identity_claims.py
│   │   ├── test_human_review.py, test_prompt_injection_defense.py
│   │   ├── test_secrets_not_persisted.py, test_social_safety.py
│   │   ├── test_unsupported_claims.py, test_url_security.py
│   ├── unit/                       # 43 dedicated unit test files
│   │   ├── test_chat_agent_loop.py, test_chat_api.py
│   │   ├── test_orchestrator.py, test_claim_ledger.py
│   │   ├── test_confidence_engine.py, test_correlation_graph.py
│   │   ├── test_crypto_validation.py, test_domain_validation.py
│   │   ├── test_evidence_lifecycle.py, test_geo_validation.py
│   │   ├── test_url_validation.py, test_sensitive_data_policy.py
│   │   ├── test_sensitive_lookup_policy.py, test_social_correlation.py
│   │   ├── test_safe_url_resolver.py, test_dns_adapter.py
│   │   ├── test_rdap_adapter.py, test_sherlock_adapter.py
│   │   ├── test_hibp_adapter.py, test_urlhaus_adapter.py
│   │   ├── test_bitcoin_format_adapter.py, test_ethereum_format_adapter.py
│   │   ├── test_blockstream_esplora_adapter.py, test_hash_adapter.py
│   │   ├── test_image_context_adapter.py, test_reverse_image_launcher.py
│   │   ├── test_nominatim_adapter.py, test_map_links_adapter.py
│   │   ├── test_local_url_heuristics.py, test_dork_classifier.py
│   │   ├── test_dork_ingester.py, test_dork_models.py
│   │   ├── test_dork_planner.py, test_dork_safety.py
│   │   ├── test_dork_search_adapter.py, test_dynamic_planner.py
│   │   ├── test_end_to_end_flow.py, test_live_smoke_test.py
│   │   ├── test_gemini_chat.py, test_conversational_extractor.py
│   │   ├── test_audit_trail.py, test_mongodb_fallback.py
│   │   └── test_mongodb_repositories.py
│   └── integration/                # Integration tests
│       └── test_dork_chat_flow.py
│
├── docs/                             # 33 documentation files
│   ├── setup.md, smoke-test.md, api-adapters.md
│   ├── security-model.md, security-review.md, threat-model.md
│   ├── domain-intelligence.md, phone-intelligence.md
│   ├── crypto-intelligence.md, blockchain-privacy.md
│   ├── geo-intelligence.md, social-correlation.md
│   ├── tool-catalogue.md, orchestration-architecture.md
│   ├── report-quality.md, url-safety.md, redirect-security.md
│   ├── face-safety.md, reverse-image-search.md
│   ├── phone-provider-review.md, phone-data-limitations.md
│   ├── provider-review-process.md, provider-terms.md
│   ├── external-data-policy.md, external-submission-policy.md
│   ├── sensitive-data-safety.md, private-material-policy.md
│   ├── privacy-and-data-sharing.md, domain-recon-authorization.md
│   ├── dork-knowledge-base.md, threat-intelligence.md
│   ├── crypto-abuse-reports.md, post-mvp-roadmap.md
│
├── tools/                            # Third-Party OSINT Tool References
│   ├── metagoofil/, osintgram/, photon/, recon-ng/
│   ├── social_mapper/, soig/, spiderfoot/, torbot/, whatweb/
│
├── opentrace-local/                  # Separate local tool bundle (sub-project)
│
├── data/                             # Runtime data directory
│   ├── fraudtrace.db               # SQLite primary database
│   ├── knowledge_index.db          # Knowledge retrieval index
│   └── osint_cache.db              # OSINT API response cache
│
├── pyproject.toml                    # Project metadata, dependencies, tool config
├── Dockerfile                        # Multi-stage Docker build
├── docker-compose.yml                # Docker Compose orchestration
├── Makefile                          # Task runner (install, dev, test, lint, docker)
├── .env.example                      # Environment variable template (85 vars)
├── .gitignore                        # Git exclusions
├── README.md                         # Setup & boot instructions
├── REPOSITORY_AUDIT.md               # Codebase audit report
└── fraudtrace_osint_agent_prd_v2.md  # Product Requirements Document
```

---

## 4. Technology Stack & Dependencies

### Runtime Dependencies

| Package | Purpose |
|---------|---------|
| `fastapi>=0.110` | Web framework (REST API + HTML pages) |
| `uvicorn>=0.28` | ASGI server |
| `sqlalchemy>=2.0` | ORM (Mapped columns, typed relationships) |
| `pydantic>=2.6` | Data validation and schemas |
| `pydantic-settings>=2.2` | Environment-based config (`.env` loading) |
| `python-multipart>=0.0.9` | File upload support for chat attachments |
| `python-dotenv>=1.0.1` | `.env` file parsing |
| `jinja2>=3.1.3` | Server-rendered HTML templates |
| `httpx>=0.27` | Async HTTP client for external API calls |
| `phonenumbers>=8.13` | Phone number parsing and validation |
| `pillow>=10.0` | Image processing (EXIF, hashing, face detection) |
| `networkx>=3.0` | Graph data structures for correlation mapping |
| `dnspython>=2.6` | DNS query resolution |

### Dev Dependencies

| Package | Purpose |
|---------|---------|
| `pytest>=8.0` | Test framework |
| `pytest-asyncio>=0.23` | Async test support |
| `ruff>=0.3` | Linter + formatter |
| `mypy>=1.9` | Static type checker (strict mode) |

### External System Dependencies (for Docker)

| Tool | Purpose |
|------|---------|
| `tesseract-ocr` | OCR text extraction from images |
| `libimage-exiftool-perl` | EXIF metadata extraction |

---

## 5. Database Layer

### Primary: SQLite (via SQLAlchemy 2.0)

Six ORM models using modern `Mapped[...]` and `mapped_column(...)` declarations:

| Model | Table | Purpose |
|-------|-------|---------|
| **Case** | `cases` | Investigation cases with title, purpose, consent flag, retention window, status |
| **TargetInput** | `target_inputs` | Clue inputs (username, URL, email, phone, UPI, crypto address) with SHA-256 dedup |
| **ToolRun** | `tool_runs` | Tool execution records with status tracking (pending→running→success/partial/error/cancelled) |
| **Evidence** | `evidence` | Findings with source URL, content hash, confidence level, verification status |
| **Relationship** | `relationships` | Links between evidence items (same_username, mentions, contradicts, etc.) |
| **AuditLog** | `audit_logs` | Immutable timestamped audit trail of all actions |

### Optional: MongoDB

- Used for conversation persistence, chat messages, and scaled evidence storage.
- **Graceful fallback:** If `MONGODB_URI` is empty or connection fails, automatically falls back to in-memory dicts or SQLite.
- Repository pattern abstracts storage: `conversation_repository`, `message_repository`, `evidence_repository`, `audit_repository`, `investigation_repository`, `tool_run_repository`.

### Cache Databases

- `osint_cache.db` — TTL-based SQLite cache for external API responses (prevents redundant calls).
- `knowledge_index.db` — Keyword index for RAG knowledge retrieval.

---

## 6. Configuration & Environment

Centralized Pydantic `Settings` class in `app/config.py` loading from `.env`:

### Key Configuration Categories (85+ environment variables)

| Category | Key Variables | Default |
|----------|--------------|---------|
| **Core** | `APP_ENV`, `DATABASE_URL`, `LLM_PROVIDER` | `development`, SQLite, `gemini` |
| **Search** | `SEARCH_PROVIDER`, `MAX_QUERIES_PER_RUN`, `MAX_RESULTS_PER_QUERY` | `manual`, 10, 10 |
| **LLM** | `GEMINI_API_KEY` | Empty (must be provided) |
| **Search Engines** | `GOOGLE_CSE_API_KEY`, `GOOGLE_CSE_ID`, `BING_SEARCH_API_KEY` | Empty |
| **IP Intelligence** | `IPQUERY_API_KEY`, `ENABLE_IPQUERY` | Empty, `false` |
| **Email Intelligence** | `HUNTER_API_KEY`, `ENABLE_HUNTER` | Empty, `false` |
| **Phone Validation** | `ABSTRACT_PHONE_API_KEY`, `NUMVERIFY_API_KEY`, `NUMLOOKUP_API_KEY`, `VERIPHONE_API_KEY` | All empty, all `false` |
| **Domain & DNS** | `DNS_TIMEOUT_SECONDS`, `RDAP_BOOTSTRAP_URL`, `ENABLE_DOMAIN_TOOLS` | 5.0s, IANA URL, `true` |
| **Threat Intel** | `ENABLE_URLHAUS`, `URLHAUS_API_KEY` | `false`, empty |
| **Crypto** | `ENABLE_BLOCKSTREAM`, `BLOCKSTREAM_API_URL` | `false`, blockstream.info |
| **Geolocation** | `ENABLE_NOMINATIM`, `NOMINATIM_USER_AGENT` | `false`, FraudTrace/1.0 |
| **Social** | `ENABLE_SHERLOCK`, `SHERLOCK_TIMEOUT_SECONDS` | `false`, 20s |
| **Breach** | `ENABLE_HIBP`, `HIBP_API_KEY`, `MAX_HIBP_QUERIES_PER_CASE` | `false`, empty, 5 |
| **Image** | `ENABLE_FACE_SIMILARITY`, `ENABLE_REVERSE_IMAGE_LAUNCHERS`, `ENABLE_IMAGE_CONTEXT` | `false`, `true`, `true` |
| **Storage** | `STORAGE_BACKEND`, `MONGODB_URI`, `MONGODB_DATABASE` | `sqlite`, empty, `fraudtrace` |
| **Safety** | `ALLOW_BILLABLE_SERVICES`, `RETENTION_DAYS`, `ENABLE_LIVE_SMOKE_TEST` | `false`, 30, `false` |

> **Design Principle:** Every external integration is **disabled by default**. The system runs fully locally in "manual" mode out of the box.

---

## 7. REST API Endpoints

### Case Management (`/api/`)

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `GET` | `/api/health` | Health check (returns status, env, timestamp) |
| `GET` | `/api/providers` | Active search provider & config info |
| `POST` | `/api/cases` | Create investigation case (requires consent acknowledgement) |
| `GET` | `/api/cases` | List all active cases |
| `GET` | `/api/cases/{id}` | Get case details |
| `DELETE` | `/api/cases/{id}` | Soft-delete case (privacy-respecting) |
| `POST` | `/api/cases/{id}/inputs` | Add target input (with normalization, dedup, sensitive data rejection) |
| `POST` | `/api/cases/{id}/plan` | Generate investigation plan (preview before execution) |
| `POST` | `/api/cases/{id}/run` | Execute investigation (runs search provider queries) |
| `POST` | `/api/runs/{id}/cancel` | Cancel a running investigation |
| `GET` | `/api/cases/{id}/evidence` | List all evidence for a case |
| `GET` | `/api/cases/{id}/relationships` | List evidence relationships |
| `POST` | `/api/cases/{id}/verify/{eid}` | Human-verify evidence |
| `POST` | `/api/cases/{id}/reject/{eid}` | Human-reject evidence |
| `GET` | `/api/cases/{id}/report` | Export investigation report (Markdown or JSON) |

### Tool & Catalogue Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `GET` | `/api/tools` | List all registered OSINT tool adapters with status |
| `GET` | `/api/tools/{name}` | Get specific tool metadata |
| `GET` | `/api/catalogue` | Browse full tool catalogue |
| `GET` | `/api/dorks/templates` | List dork templates |
| `POST` | `/api/dorks/classify` | Classify input to matching dork templates |

### Conversational Agent (`/api/chat/`)

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/api/chat/conversations` | Start new investigation conversation with initial clues |
| `POST` | `/api/chat/conversations/{id}/messages` | Send follow-up message or additional clues |
| `POST` | `/api/chat/conversations/{id}/approve-plan` | Approve or reject proposed investigation plan |
| `POST` | `/api/chat/conversations/{id}/stop` | Stop an active investigation |
| `GET` | `/api/chat/conversations/{id}/status` | Poll conversation state |
| `GET` | `/api/chat/conversations/{id}/timeline` | Get full conversation timeline |
| `POST` | `/api/chat/conversations/{id}/export` | Export conversation results |
| `POST` | `/api/chat/conversations/{id}/attachments` | Upload image/file attachment for analysis |
| `POST` | `/api/chat/general` | General-purpose Gemini chat (non-investigation) |

---

## 8. Conversational Chat Agent

The **Chat Agent Engine** (`app/core/chat_agent.py`, 1000+ lines) is the brain of the system. It implements a full **ReAct (Reason + Act) loop**:

### Workflow

```
User Message
    ↓
1. Clue Extraction (regex + LLM-assisted)
    → Detects: usernames, emails, phones, URLs, domains, crypto addresses, UPI, images
    → Rejects: passwords, session tokens, OTPs, cookies
    ↓
2. Dynamic Tool Planning
    → Matches clues to tool capabilities from the registry
    → Generates an ordered investigation plan
    → Presents plan to user for ONE-TIME APPROVAL
    ↓
3. ReAct Execution Loop (after approval)
    → Iterates through plan steps autonomously
    → Calls OSINT tool adapters via registry
    → Ingests results into Evidence store
    → Discovers new entities → chains into subsequent steps
    → Checks cancel/stop tokens between steps
    ↓
4. Post-Execution Analysis
    → Confidence Engine scoring
    → Correlation Graph relationship mapping
    → Claim Ledger synthesis
    → Final Answer Validator checks
    ↓
5. Report Generation
    → Structured Markdown or JSON report
    → Includes disclaimers, provenance, confidence levels
```

### Clue Types Supported

| Type | Examples |
|------|----------|
| `username` | `@john_doe`, `john.doe.99` |
| `public_url` | `https://instagram.com/john_doe` |
| `email` | `john@example.com` |
| `phone` | `+91-9876543210`, `09876543210` |
| `upi` | `john@upi`, `9876543210@paytm` |
| `domain` | `example.com`, `suspicious-shop.xyz` |
| `url` | `https://phishing-site.com/login` |
| `image` | Uploaded image files |
| `crypto_address` | `1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2`, `0x742d35Cc6634C0532925a3b844Bc9e7595f2bD18` |
| `display_name` | `John Smith`, `Scammer_2024` |
| `hash` | `sha256:abc123...`, file hashes |
| `ip_address` | `203.0.113.42` |

---

## 9. OSINT Tool Adapters (35 Adapters)

All adapters implement the `OSINTToolProvider` protocol and are registered in `app/tools/registry.py`. Each adapter declares:
- Metadata (name, description, supported inputs, risk level, required API keys)
- `is_enabled()` — checks config flags and API key availability
- `execute(input)` → `OSINTToolOutput` — runs the tool and returns structured results

### Adapter Inventory by Category

#### Category 1: IP Intelligence
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `ipquery` | IP address | IPQuery.io | Optional (free tier) | Disabled |

#### Category 2: Email Intelligence
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `hunter_email_verifier` | Email | Hunter.io | Yes | Disabled |

#### Category 3: Domain & DNS Intelligence
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `dns_domain` | Domain | dnspython (direct DNS queries) | No | **Enabled** |
| `rdap` | Domain | IANA RDAP bootstrap | No | **Enabled** |

#### Category 4: URL & Threat Intelligence
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `local_url_heuristics` | URL | Local pattern analysis | No | **Enabled** |
| `urlhaus_lookup` | URL/Domain | URLhaus (abuse.ch) | No | Disabled |

#### Category 5: File & Hash Forensics
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `file_hash` | File path | Local hashlib | No | **Enabled** |

#### Category 6: Cryptocurrency Intelligence
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `bitcoin_format` | Bitcoin address | Local validation (P2PKH/P2SH/Bech32) | No | **Enabled** |
| `ethereum_format` | ETH address | Local validation (EIP-55 checksum) | No | **Enabled** |
| `blockstream_esplora` | Bitcoin address | Blockstream.info public API | No | Disabled |

#### Category 7: Phone Number Intelligence
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `phone_phonenumbers` | Phone | Python phonenumbers (offline) | No | **Enabled** |
| `libphonenumber` | Phone | Google libphonenumber (offline) | No | **Enabled** |
| `abstract_phone` | Phone | AbstractAPI | Yes | Disabled |
| `numverify` | Phone | Numverify API | Yes | Disabled |
| `numlookup` | Phone | Numlookup API | Yes | Disabled |
| `veriphone` | Phone | Veriphone API | Yes | Disabled |

#### Category 8: Image & Visual Forensics
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `exiftool` | Image file | ExifTool CLI | No (needs binary) | **Enabled** |
| `imagehash` | Image file | Pillow pHash/dHash | No | **Enabled** |
| `tesseract` | Image file | Tesseract OCR | No (needs binary) | **Enabled** |
| `face_quality` | Image file | Pillow face detection metrics | No | Disabled |
| `image_context` | Image file | Aggregates EXIF+hash+OCR | No | **Enabled** |
| `reverse_image_launcher` | Image/URL | Generates manual search links | No | **Enabled** |

#### Category 9: Graph & Relationship Mapping
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `networkx_graph` | Evidence data | NetworkX library | No | **Enabled** |

#### Category 10: Geographic & Map Verification
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `nominatim` | Coordinates/Address | OpenStreetMap Nominatim | No | Disabled |
| `map_links` | Coordinates | Generates Google/OSM map links | No | **Enabled** |

#### Category 11: Social Profile Correlation
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `sherlock` | Username | Sherlock CLI | No (needs binary) | Disabled |

#### Category 12: Breach Notification
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `hibp_notification` | Email | Have I Been Pwned API | Yes | Disabled |

#### Category 13: Search & Dork
| Adapter | Input | Source | API Key Required | Default |
|---------|-------|--------|-----------------|---------|
| `dork_search` | Query string | Safe Google dork builder | No | **Enabled** |

### Search Providers (separate from OSINT adapters)

| Provider | Type | Purpose |
|----------|------|---------|
| `ManualProvider` | Default | Generates clickable Google Search links, no API calls |
| `MockProvider` | Testing | Returns deterministic fixture results |
| `GoogleCSEProvider` | Live | Google Custom Search Engine with caching & rate limiting |

---

## 10. Tool Catalogue System

The **Tool Catalogue** (`app/catalogue/tool_catalogue.py`, 2273 lines) is a massive structured registry of **100+ OSINT tools** with metadata:

```python
class ToolCatalogueEntry(BaseModel):
    name: str                    # Unique slug
    display_name: str            # Human-readable name
    category: str                # OSINT category
    description: str             # Detailed description
    integration_type: "catalogue_only" | "mock" | "verified_adapter" | "blocked"
    input_types: list[str]       # Accepted input types
    output_types: list[str]      # Output finding types
    requires_api_key: bool
    free_tier_status: "free" | "free_tier" | "paid" | "self_hosted" | "unverified"
    risk_level: "low" | "medium" | "high"
    public_only: bool            # Enforces public data only
    login_required: bool
    legal_notes: str | None      # Terms and legal warnings
    ...
```

**Integration Tiers:**
- `verified_adapter` — Has a working adapter in `app/tools/adapters/`
- `catalogue_only` — Documented and reviewed but no adapter yet
- `mock` — Has a mock implementation for testing
- `blocked` — Reviewed and rejected (violates safety policy)

---

## 11. Dork Search Engine

A complete **Google Dork knowledge base and query planner** (`app/dorks/`):

| Module | Purpose |
|--------|---------|
| `models.py` | `DorkTemplate`, `DorkQuery`, `DorkResult` Pydantic models |
| `dork_catalogue.py` | Curated collection of safe investigation-ready dork templates |
| `dork_classifier.py` | Matches input clues (username, domain, email) to relevant dork templates |
| `dork_parser.py` | Parses and validates Google dork syntax (`site:`, `inurl:`, `intitle:`, `"exact"`) |
| `dork_safety.py` | Blocks dangerous or PII-exposing dork patterns |
| `query_planner.py` | Builds multi-step investigation plans using dork combinations |
| `link_extractor.py` | Extracts structured links from dork search results |
| `provenance.py` | Tracks which dork template generated each result |
| `repository_ingester.py` | Loads dork templates from `knowledge/dorks/` markdown files |
| `live_smoke_test.py` | Controlled live validation (triple-gated: env flag + confirmation string + runtime check) |

### Knowledge Base Templates

- `knowledge/dorks/username-templates.md` — Username-based search patterns
- `knowledge/dorks/domain-templates.md` — Domain investigation patterns
- `knowledge/dorks/display-name-templates.md` — Display name search patterns
- `knowledge/dorks/blocked-policy.md` — Blocked/forbidden dork patterns

---

## 12. Knowledge Base & Retrieval (RAG)

A local **Retrieval-Augmented Generation (RAG)** system in `app/knowledge/`:

| Module | Purpose |
|--------|---------|
| `loader.py` | Loads all `.md` files from `knowledge/` directory tree |
| `chunker.py` | Splits documents into retrieval-sized chunks with overlap |
| `index.py` | Builds keyword-based inverted index stored in `knowledge_index.db` |
| `retriever.py` | Retrieves relevant knowledge chunks for a query (TF-IDF-like scoring) |
| `metadata.py` | Tracks document metadata (source file, last modified, chunk count) |
| `schemas.py` | Pydantic models for knowledge chunks and retrieval results |
| `validator.py` | Validates knowledge base integrity and completeness |

### Knowledge Content (36 markdown files)

Organized into 4 categories:
1. **System Policies** (8 files) — Safety, privacy, evidence handling, confidence scoring, source trust, tool selection, output formatting
2. **Dork Templates** (4 files) — Username, domain, display name patterns + blocked policy
3. **Investigation Methodologies** (10 files) — Per-clue-type playbooks (username, email, phone, domain, image, crypto, UPI, URL, display name, multi-clue)
4. **Tool Documentation** (14 files) — How to use each tool adapter category

---

## 13. Investigation Orchestrator

The **Orchestrator** (`app/core/orchestrator.py`) manages guided investigations:

```python
class PlanStep(BaseModel):
    step_id: int
    tool_name: str          # Which OSINT adapter to use
    input_type: str         # What type of input to provide
    input_value: str        # The actual input value
    rationale: str          # Why this step is proposed
    user_confirmed: bool    # Must be True before execution
    authorization_scope: str | None  # Scope of authorization

class InvestigationPlan(BaseModel):
    plan_id: str
    case_id: int
    steps: list[PlanStep]
    budget_remaining: int   # Queries left in budget
    status: str             # draft, approved, running, completed, cancelled
```

**Key features:**
- Gemini 3.5 proposes tools from registry; execution requires **explicit plan approval**
- Enforces `MAX_QUERIES_PER_RUN` budget cap
- Supports cancel/stop token checking mid-investigation
- Only registered and enabled adapters are executed
- Automatically ingests tool outputs into Evidence via `evidence_ingest` module

---

## 14. Evidence Pipeline

### Evidence Ingestion (`app/core/evidence_ingest.py`)

- Converts raw OSINT tool outputs into structured `Evidence` records
- Auto-classifies evidence status (`public_fact`, `source_claim`, `unverified_lead`)
- Applies content hashing for deduplication

### Evidence Deduplication (`app/evidence/deduplicator.py`)

- URL canonicalization: normalizes protocol, subdomain, sorts query params, drops tracking UTMs
- Content hashing: SHA-256 of normalized content
- Merges duplicate findings into single evidence entries

### Evidence Store (`app/evidence/store.py`)

- CRUD operations for evidence records
- Human verification workflow (verify / reject)
- Confidence cap enforcement (OSINT-only evidence capped at "medium")
- Audit logging for every evidence action

### Evidence Lifecycle (`app/core/evidence_lifecycle.py`)

- Retention window enforcement (default: 30 days)
- Soft deletion with audit trail
- Privacy-respecting cleanup

---

## 15. Confidence Engine

The **Explainable Confidence Engine** (`app/core/confidence_engine.py`) scores evidence:

### Confidence Levels

| Level | Score Range | Meaning |
|-------|------------|---------|
| `low` | 0.0 – 0.39 | Unverified lead, single source |
| `medium` | 0.4 – 0.69 | Multiple corroborating sources |
| `high` | 0.7 – 1.0 | Only with human verification + multiple sources |

### Hard-Coded Boundaries (Cannot Be Overridden)

| Signal Type | Max Confidence | Classification |
|-------------|---------------|----------------|
| Username match alone | LOW | Lead only |
| Display name match | LOW | Lead only |
| Face similarity | UNSUPPORTED | Cannot be used as identity proof |
| Single abuse report | LOW | Source-reported claim |
| DNS/RDAP metadata | LOW | Technical observation only |
| Phone carrier data | LOW | Numbering-plan metadata only |
| Blockchain activity | LOW | Public ledger fact only |
| HIBP breach exposure | LOW | Exposure notification only |
| Any contradiction | Downgrade to LOW | Contradicted |

---

## 16. Correlation Graph

The **Correlation Graph** (`app/core/correlation_graph.py`) maps relationships between evidence:

### Allowed Relationship Types

```
same_exact_username, same_variant_username, same_public_url,
same_domain, same_image_hash, same_transaction_reference,
mentions, links_to, contradicts, possible_association
```

### FORBIDDEN Relationship Types (Automatically Blocked)

```
same_person, confirmed_identity, same_owner,
same_home_address, same_phone_subscriber
```

> **Rule:** OSINT evidence provides investigative leads, NOT identity proof. The system will never claim two accounts belong to the same person.

---

## 17. Claim Ledger

The **Claim Ledger** (`app/core/claim_ledger.py`) synthesizes investigation findings:

- Tracks individual claims with supporting evidence references
- Classifies claims by type (observation, lead, correlation, pattern)
- Links claims to their evidence provenance
- Prevents unsupported/over-confident claims

---

## 18. Report Exporter

The **Report Exporter** (`app/reports/exporter.py`) generates two formats:

### Markdown Report Structure

```markdown
# FraudTrace Investigation Report
## Case: [Title]
### Purpose & Authorization
### Target Inputs
### Investigation Timeline (Tool Runs)
### Evidence Board (with confidence levels)
### Evidence Relationships
### Key Observations & Leads
### Disclaimers & Limitations
### Recommended Next Steps
```

### JSON Report Structure

Complete structured export with all case data, evidence, relationships, and metadata suitable for programmatic processing.

### Report Safety Features

- **Final Answer Validator** (`app/core/final_answer_validator.py`) — checks reports before delivery
- Ensures no over-confident identity claims
- Adds mandatory disclaimers
- Validates provenance chains

---

## 19. Safety, Security & Privacy Systems

### SSRF Protection (`app/core/ssrf.py`)

Blocks internal network access:
- RFC 1918 private ranges (10.x, 172.16-31.x, 192.168.x)
- Loopback addresses (127.0.0.1, ::1)
- Link-local (169.254.x.x, fe80::)
- Multicast addresses
- Internal domains (localhost, *.internal, *.local)
- Non-HTTP schemes

### Sensitive Data Policy (`app/core/sensitive_data_policy.py`)

Rejects at input:
- Passwords, session cookies, OTPs, bearer tokens
- Private API keys, credit card numbers
- Social security numbers, Aadhaar numbers
- Private encryption keys

### URL Validation (`app/core/url_validation.py`)

- Protocol validation (HTTPS preferred, HTTP allowed)
- Domain extraction and TLD validation
- Redirect chain following with hop limits
- Suspicious URL pattern detection

### Domain Validation (`app/core/domain_validation.py`)

- TLD validation against known list
- Typosquatting detection patterns
- Domain age and registration checks (via RDAP)

### Crypto Validation (`app/core/crypto_validation.py`, 38KB)

- Bitcoin address format validation (P2PKH, P2SH, Bech32, Bech32m)
- Ethereum address EIP-55 checksum validation
- Address type classification
- Explicit: blockchain data = public ledger facts, NOT wallet owner identity

### Geographic Validation (`app/core/geo_validation.py`)

- Coordinate range validation
- Precision limiting (prevents exact home address resolution)
- Sensitive location detection

### Social Correlation Safety (`app/core/social_correlation.py`)

- Username similarity scoring with explicit caps
- Prevents "same person" conclusions from username matches alone
- Cross-platform correlation requires multiple independent signals

### Secure Logging (`app/core/secure_logging.py`)

- Structured JSON log formatting
- Automatic redaction of all loaded API keys in log output
- No secrets ever written to log files

### Knowledge Grounding Validator (`app/core/knowledge_grounding_validator.py`)

- Validates that tool steps proposed by the LLM are grounded in the knowledge base
- Prevents hallucinated tool names or capabilities
- Ensures tool inputs match declared supported types

### Prompt Injection Defense

- Input sanitization before LLM processing
- System instruction hardening
- Output validation after LLM generation

---

## 20. Server-Rendered Web UI

### Pages

| Page | Template | URL | Purpose |
|------|----------|-----|---------|
| Welcome | `welcome.html` | `/` | Consent & authorization gate (cookie-based) |
| Dashboard | `dashboard.html` | `/dashboard` | List all cases, create new |
| New Case | `new_case.html` | `/new-case` | Create investigation case form |
| Case Detail | `case_detail.html` | `/case/{id}` | Full case view with evidence, manual queries, tools |
| Chat | `chat.html` | `/chat` | Conversational investigation interface |
| Catalogue | `catalogue.html` | `/catalogue` | Browse all OSINT tools with status |
| Help | `help.html` | `/help` | Methodology documentation |

### UI Design

- **Dark theme** with professional cybersecurity aesthetic
- **Responsive** layout with mobile support
- **Interactive chat interface** with real-time message streaming
- **Evidence board** with verify/reject buttons
- **Manual search links** — clickable Google Search links for each username variant
- **Tool status indicators** — shows which adapters are enabled/configured

### Frontend Assets

- `app/static/css/chat.css` (17KB) — Chat interface styling
- `app/static/js/chat.js` (25KB) — Chat interface JavaScript with:
  - Message rendering (user/assistant/system/tool)
  - Plan approval UI
  - File upload handling
  - Timeline display
  - Export functionality
  - Auto-scroll and typing indicators

---

## 21. Docker & Deployment

### Dockerfile (Multi-Stage)

```dockerfile
FROM python:3.13-slim AS base
# Installs: tesseract-ocr, exiftool, curl
# Creates non-root user: fraudtrace (UID 1000)
# Exposes port 8000
# Health check: /api/health every 30s
# Persistent volume: /app/data
```

### Docker Compose

```yaml
services:
  fraudtrace:
    build: .
    ports: "127.0.0.1:8000:8000"  # Localhost-only binding
    environment:
      - APP_ENV=production
      - SEARCH_PROVIDER=manual
      - ENABLE_OPTIONAL_TOOLS=false
    volumes:
      - fraudtrace_data:/app/data
```

### Makefile Commands

| Command | Action |
|---------|--------|
| `make install` | Install project in editable mode |
| `make dev` | Run development server with hot-reload |
| `make test` | Run pytest suite |
| `make lint` | Run ruff linter |
| `make format` | Auto-format code |
| `make check` | Full quality check (lint + format + mypy) |
| `make docker-build` | Build Docker image |
| `make docker-up` | Start Docker stack |
| `make docker-down` | Stop Docker stack |

---

## 22. Test Suite

### Test Coverage Summary

| Category | File Count | What's Tested |
|----------|-----------|---------------|
| **API Integration** | 1 (`test_api.py`) | All REST endpoints, case CRUD, evidence flow |
| **Adapter Tests** | 3 (`test_osint_adapters.py`, `test_phase3_adapters.py`, `test_phone_adapters.py`) | All 35 adapter execute/metadata/validation |
| **Search Providers** | 2 (`test_search_provider.py`, `test_google_cse_provider.py`) | Manual, mock, Google CSE providers |
| **Core Logic** | 4 (`test_normalizer.py`, `test_classifier.py`, `test_deduplicator.py`, `test_logging.py`) | Input normalization, classification, dedup |
| **Safety Tests** | 16 files in `tests/safety/` | SSRF, breach safety, chat safety, crypto security, domain scope, dork safety, geo safety, graph claims, human review, prompt injection, secrets persistence, social safety, unsupported claims, URL security, confidence limits |
| **Unit Tests** | 43 files in `tests/unit/` | Every core module, adapter, validator, engine |
| **Integration** | 1 (`tests/integration/test_dork_chat_flow.py`) | End-to-end dork+chat flow |
| **Catalogue** | 1 (`test_catalogue.py`) | Tool catalogue validation |
| **Total** | **~75+ test files** | |

### Key Safety Tests

| Test File | What It Validates |
|-----------|-------------------|
| `test_breach_safety.py` | HIBP adapter never exposes actual passwords |
| `test_chat_safety.py` | Chat agent rejects sensitive credentials |
| `test_confidence_limits.py` | Confidence caps enforced correctly |
| `test_crypto_security.py` | Crypto validation doesn't claim wallet ownership |
| `test_domain_scope.py` | Domain tools stay within authorized scope |
| `test_dork_safety_boundaries.py` | Dangerous dork patterns blocked |
| `test_geo_safety.py` | Geo queries don't resolve exact home addresses |
| `test_graph_identity_claims.py` | Forbidden relationships (same_person) blocked |
| `test_human_review.py` | Human verification workflow works correctly |
| `test_prompt_injection_defense.py` | LLM prompt injection attempts rejected |
| `test_secrets_not_persisted.py` | API keys never written to DB or logs |
| `test_social_safety.py` | Social correlation doesn't over-claim |
| `test_unsupported_claims.py` | Unsupported evidence types correctly flagged |
| `test_url_security.py` | SSRF and unsafe URLs blocked |

---

## 23. Documentation Library

33 documentation files in `docs/`:

| Document | Topic |
|----------|-------|
| `setup.md` | Installation and configuration guide |
| `smoke-test.md` | How to run validation tests |
| `api-adapters.md` | Adapter development guide |
| `security-model.md` | Security architecture overview |
| `security-review.md` | Security audit findings |
| `threat-model.md` | Threat modeling document |
| `domain-intelligence.md` | Domain investigation methodology |
| `phone-intelligence.md` | Phone number investigation |
| `crypto-intelligence.md` | Cryptocurrency investigation |
| `blockchain-privacy.md` | Blockchain privacy considerations |
| `geo-intelligence.md` | Geographic intelligence |
| `social-correlation.md` | Social profile correlation |
| `tool-catalogue.md` | Tool catalogue overview |
| `orchestration-architecture.md` | Investigation orchestration design |
| `report-quality.md` | Report quality standards |
| `url-safety.md` | URL validation and safety |
| `redirect-security.md` | URL redirect security |
| `face-safety.md` | Face detection limitations & safety |
| `reverse-image-search.md` | Reverse image search methodology |
| `phone-provider-review.md` | Phone API provider comparison |
| `phone-data-limitations.md` | Phone data accuracy limitations |
| `provider-review-process.md` | How providers are evaluated |
| `provider-terms.md` | API provider terms compliance |
| `external-data-policy.md` | External data handling policy |
| `external-submission-policy.md` | External submission rules |
| `sensitive-data-safety.md` | Sensitive data handling |
| `private-material-policy.md` | Private material exclusion |
| `privacy-and-data-sharing.md` | Privacy and data sharing rules |
| `domain-recon-authorization.md` | Domain reconnaissance scope |
| `dork-knowledge-base.md` | Google dork knowledge base |
| `threat-intelligence.md` | Threat intelligence overview |
| `crypto-abuse-reports.md` | Crypto abuse report handling |
| `post-mvp-roadmap.md` | Future development roadmap |

---

## 24. What Is NOT Built Yet / Limitations

### Not Implemented

1. **Live Instagram scraping** — Never planned. Only public search links and cached results.
2. **Face recognition / biometric matching** — Explicitly blocked by safety policy. Only face quality metrics.
3. **Login automation / fake accounts** — Explicitly forbidden.
4. **UPI enrichment via bank APIs** — No private banking integrations.
5. **Paid breach database lookups** — Only HIBP notification (exposure count, not actual passwords).
6. **Production LLM fine-tuning** — Uses Gemini API with system prompts, no custom model.
7. **Real-time web scraping** — No Selenium/Playwright. Only API-based data retrieval.
8. **Multi-user authentication** — No user accounts or role-based access control yet.
9. **Production-grade MongoDB deployment** — MongoDB integration exists but is optional.

### Current Limitations

1. **Gemini API key required for chat** — Without it, chat falls back to rule-based responses.
2. **External adapters disabled by default** — Must explicitly enable and configure API keys.
3. **No persistent queue** — Investigation execution is synchronous within the request.
4. **Single-tenant** — Designed for individual analyst use, not multi-tenant SaaS.
5. **Knowledge base is keyword-based** — Not true vector/embedding search (no external embedding model).

---

## Summary Stats

| Metric | Count |
|--------|-------|
| Python source files | ~80+ |
| Lines of Python code | ~15,000+ |
| OSINT tool adapters | 35 |
| Tool catalogue entries | 100+ |
| REST API endpoints | 25+ |
| Test files | 75+ |
| Documentation files | 33 |
| Knowledge base files | 36 |
| Environment variables | 85+ |
| HTML templates | 8 |
| Safety/policy modules | 12+ |

---

*This document was generated to provide complete context for handoff or continuation of the FraudTrace OSINT Agent project.*

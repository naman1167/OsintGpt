# Argus — Cyber Intelligence & OSINT Reconnaissance Engine

Argus is an all-seeing, defensive cyber intelligence and digital footprint reconnaissance platform for investigating fraud, threat networks, impostor identities, and multi-vector selectors (Phone, Email, Handles, Biometrics, Crypto, and Infrastructure). It enforces multi-tenant workspace isolation, sliding-window rate limiting, and publication-grade dossier compilation.

---

## 1. Quick Start (Mock / Manual Mode - Zero Keys Required)

By default, FraudTrace runs in completely local **Manual / Mock Mode** without requiring any external API keys or cloud credentials.

### Installation

```bash
# 1. Clone repository and create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -e ".[dev]"

# 3. Start local development server
uvicorn app.main:app --reload --port 8000
```

Open your browser to `http://127.0.0.1:8000` to access the Investigation Cockpit and `http://127.0.0.1:8000/catalogue` to browse the OSINT Tool Catalogue.

---

## 2. Verified Adapters & Execution Tiers

All external integrations are strictly optional, disabled by default, and controlled by environment flags. Local analysis adapters execute entirely on your machine without external transmission.

### Verified Adapters (Phase 3)

| Adapter | Capability | Risk Level | Execution Environment | Default State |
|---|---|---|---|---|
| **Manual Provider** | Search Queries | Low | Local Generator | Enabled (Default) |
| **Mock Provider** | Simulated Search | Low | Local Fixture | Enabled |
| **Google CSE** | Web Search | Low | Official Google API | Disabled |
| **IPQuery** | IP Intelligence | Low | Public API | Disabled |
| **Hunter.io** | Email Deliverability | Medium (Confirm Req) | Official API | Disabled |
| **libphonenumber** | Phone Metadata | Low | Local Library | Enabled (Local) |
| **dns_domain** | Passive DNS & SPF/DMARC | Low | Local Resolver (`dnspython`) | Enabled (Local) |
| **rdap** | RDAP Registration Lifecycle | Low | Public IANA RDAP Bootstrap | Enabled (Local) |
| **local_url_heuristics** | URL Heuristics & Lookalikes | Low | Local Rules Engine | Enabled (Local) |
| **file_hash** | Multi-Cryptographic Hashing | Low | Local Standard Library | Enabled (Local) |
| **urlhaus_lookup** | Malware Threat Telemetry | Medium (Confirm Req) | abuse.ch URLhaus API | Disabled |
| **bitcoin_format** | Bitcoin Address & Tx Validation | Low | Local Base58/Bech32 | Enabled (Local) |
| **ethereum_format** | EVM Address & EIP-55 Validation | Low | Local EVM Validator | Enabled (Local) |
| **blockstream_esplora** | Bitcoin Public Ledger Explorer | Medium (Confirm Req) | Blockstream Esplora API | Disabled |
| **crypto_abuse_reports** | Crypto Abuse Reports Reference | Medium | Catalogue Only (No API Verified) | Catalogue Only |
| **nominatim** | OSM Geocoding (Forward/Reverse) | Medium (Confirm Req) | OpenStreetMap Nominatim API | Disabled (User-Agent Req) |
| **map_links** | Static Map Links (OSM/Google/Bing) | Low | Local Link Generation | Enabled (Local) |
| **reverse_image_launcher** | Reverse Image Search Launchers | Medium (Confirm Req) | Google/Bing/Yandex/TinEye | Enabled (Manual Links Only) |
| **image_context** | Local Image Context Aggregator | Low | Local Hash/EXIF/pHash/OCR | Enabled (Local) |
| **sherlock** | Username Discovery Engine | Medium (Confirm Req) | Public Subprocess / Allowlist | Disabled |
| **hibp_notification** | HIBP Breach Exposure Notification | Medium (Confirm & Auth) | HaveIBeenPwned API v3 | Disabled (Minimal Meta Only) |
| **ExifTool / PIL** | EXIF Metadata | Low | Local Processing | Enabled (Local) |
| **ImageHash** | Hashes & Perceptual | Low | Local Processing | Enabled (Local) |
| **Tesseract OCR** | Text Extraction | Low | Local Binary | Enabled (Local) |
| **Face Quality** | Detection & Quality | Low | Local Processing | Enabled (Local) |
| **NetworkX Graph** | Case Link Analysis | Low | Local Database | Enabled (Local) |

---

## 3. Configuration (`.env`)

Create a local `.env` file (copied from `.env.example`):

```env
APP_ENV=development
DATABASE_URL=sqlite:///./data/fraudtrace.db

# Search Provider (manual | mock | google_cse)
SEARCH_PROVIDER=manual
GOOGLE_CSE_API_KEY=
GOOGLE_CSE_ID=

# External OSINT Adapters
ENABLE_OPTIONAL_TOOLS=false
ENABLE_IPQUERY=false
ENABLE_HUNTER=false
IPQUERY_API_KEY=
HUNTER_API_KEY=
IPQUERY_BASE_URL=https://api.ipquery.io
HUNTER_BASE_URL=https://api.hunter.io/v2
OSINT_CACHE_TTL_SECONDS=86400
MAX_EXTERNAL_REQUESTS_PER_RUN=5

# Capabilities & Safety Limits
ENABLE_FACE_SIMILARITY=false
ENABLE_PHONE_CLOUD_APIS=false
ENABLE_BREACH_APIS=false
ENABLE_CRYPTO_APIS=false
MAX_IMAGE_SIZE_BYTES=10000000
MAX_OCR_SECONDS=20
MAX_FACE_IMAGES_PER_RUN=3

# Hard Billing Guard
ALLOW_BILLABLE_SERVICES=false
```

---

## 4. Privacy, Quota Protection & Storage

- **What Data is Sent Externally**: Only the target clue value (e.g. public IP or email address) or site-restricted search query. Never sends case notes, passwords, cookies, or user session data.
- **What is Stored Locally**: Investigation cases, target clues, normalized entities, evidence leads, audit logs, and local response caches (`data/fraudtrace.db`, `data/osint_cache.db`, `data/google_cse_cache.db`).
- **Quota Protection & Billing Guard**: `ALLOW_BILLABLE_SERVICES=false` blocks outgoing requests if daily limits are exhausted. Responses are cached locally for `OSINT_CACHE_TTL_SECONDS` (default: 24h) to avoid burning quotas on duplicate queries.
- **Secret Redaction**: API keys and tokens are automatically redacted from all audit logs and user-facing API outputs.

---

## 5. Legal & Ethical Boundaries

- **Consent & Authorization**: Cases require explicit lawful purpose acknowledgement before investigation runs can execute.
- **No Unrestricted Autonomy**: All findings begin with `unverified_lead` status and `low` confidence until human review.
- **No Biometric Surveillance or Public Face Search**: Facial capabilities evaluate technical quality and sharpness only; no face identification or social matching.
- **No Subscriber Identity Tracking**: Phone metadata provides telecom routing and line type only; strictly no subscriber names or home addresses.
- **No Intrusive Probing**: The agent prohibits private-account access, credentialed scraping, dark-web lookups, breach databases, or active penetration testing.

---

## 6. Running the Test Suite

```bash
# Run unit & safety tests
pytest --tb=short -v

# Run linter checks
ruff check .

# Run code format checks
ruff format --check .

# Run strict type checking
mypy app tests
```

---

## 7. Documentation References

- [Setup & Installation Guide](docs/setup.md)
- [Local Smoke Test Guide](docs/smoke-test.md)
- [Security Model & Boundaries](docs/security-model.md)
- [Security Review (MVP)](docs/security-review.md)
- [Threat Model & Security Controls](docs/threat-model.md)
- [Gemini Orchestration & Wiring](docs/orchestration-architecture.md)
- [Report Quality & Human Review](docs/report-quality.md)
- [Sensitive Data Safety & Breach Boundaries](docs/sensitive-data-safety.md)
- [OSINT Tool Catalogue](docs/tool-catalogue.md)
- [Provider Review Process (12-Step Checklist)](docs/provider-review-process.md)
- [Facial Data Safety & Privacy Policy](docs/face-safety.md)
- [Phone Metadata & Numbering Limitations](docs/phone-data-limitations.md)
- [External Data Handling Policy](docs/external-data-policy.md)
- [Provider Terms & Privacy](docs/provider-terms.md)
- [OSINT API Adapters Guide](docs/api-adapters.md)
- [Post-MVP Feature Roadmap](docs/post-mvp-roadmap.md)

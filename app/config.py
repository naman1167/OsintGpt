from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_ENV: str = "development"
    DATABASE_URL: str = "sqlite:///./data/fraudtrace.db"
    LLM_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str | None = None
    GEMINI_KEY_PHONE: str | None = None
    GEMINI_KEY_SOCIAL: str | None = None
    GEMINI_KEY_ORCHESTRATOR: str | None = None
    GEMINI_KEY_CHAT: str | None = None
    GEMINI_API_KEYS: str | None = None  # Comma-separated pool e.g. "key1,key2,key3"
    GOOGLE_CSE_API_KEY: str | None = None
    GOOGLE_CSE_ID: str | None = None
    BING_SEARCH_API_KEY: str | None = None
    HIBP_API_KEY: str | None = None
    SEARCH_PROVIDER: str = "manual"
    MAX_QUERIES_PER_RUN: int = 25
    MAX_RESULTS_PER_QUERY: int = 15
    MAX_FETCH_BYTES: int = 2000000
    ENABLE_OPTIONAL_TOOLS: bool = True
    ENABLE_EXTERNAL_IMAGE_UPLOADS: bool = False
    RETENTION_DAYS: int = 30
    ALLOW_BILLABLE_SERVICES: bool = False
    SEARCH_CACHE_TTL: int = 86400

    # Live Smoke Test Safety Gates (disabled by default, requires manual confirmation)
    ENABLE_LIVE_SMOKE_TEST: bool = False
    LIVE_SMOKE_TEST_CONFIRMATION: str = ""

    # OSINT API Adapters
    IPQUERY_API_KEY: str | None = None
    HUNTER_API_KEY: str | None = None
    IPQUERY_BASE_URL: str = "https://api.ipquery.io"
    HUNTER_BASE_URL: str = "https://api.hunter.io/v2"
    OSINT_CACHE_TTL_SECONDS: int = 86400
    MAX_EXTERNAL_REQUESTS_PER_RUN: int = 15
    ENABLE_IPQUERY: bool = True
    ENABLE_HUNTER: bool = False

    # Phase 3: Capabilities and Safety Limits
    ENABLE_FACE_SIMILARITY: bool = False
    ENABLE_PHONE_CLOUD_APIS: bool = False
    ENABLE_BREACH_APIS: bool = False
    ENABLE_CRYPTO_APIS: bool = False
    MAX_IMAGE_SIZE_BYTES: int = 10000000
    MAX_OCR_SECONDS: int = 20
    MAX_FACE_IMAGES_PER_RUN: int = 3

    # Phone Cloud APIs & CLI Tools
    ABSTRACT_PHONE_API_KEY: str | None = None
    NUMVERIFY_API_KEY: str | None = None
    NUMLOOKUP_API_KEY: str | None = None
    VERIPHONE_API_KEY: str | None = None
    ENABLE_ABSTRACT_PHONE: bool = False
    ENABLE_NUMVERIFY: bool = False
    ENABLE_NUMLOOKUP: bool = False
    ENABLE_VERIPHONE: bool = False

    # Phone Intelligence Tools
    ENABLE_PHONEINFOGA: bool = True
    PHONEINFOGA_PATH: str = "phoneinfoga"
    PHONEINFOGA_TIMEOUT_SECONDS: float = 20.0

    ENABLE_IGNORANT: bool = True
    IGNORANT_PATH: str = "ignorant"
    IGNORANT_TIMEOUT_SECONDS: float = 25.0

    ENABLE_WHATSAPP_PROBE: bool = True
    WHATSAPP_PROBE_TIMEOUT_SECONDS: float = 12.0

    # Osintgram Instagram Adapter
    OSINTGRAM_ENABLED: bool = True
    OSINTGRAM_REPO_PATH: str = "tools/osintgram"
    OSINTGRAM_ALLOW_AUTHORIZED_SESSION: bool = True
    OSINTGRAM_USERNAME: str | None = None
    OSINTGRAM_PASSWORD: str | None = None
    OSINTGRAM_SESSION_ID: str | None = None
    INSTAGRAM_SESSION_ID: str | None = None
    OSINTGRAM_HIKERAPI_TOKEN: str | None = None
    OSINTGRAM_TIMEOUT_SECONDS: float = 30.0

    # Domain & DNS Intelligence
    DNS_TIMEOUT_SECONDS: float = 5.0
    RDAP_BOOTSTRAP_URL: str = "https://data.iana.org/rdap/dns.json"
    ENABLE_DOMAIN_TOOLS: bool = True

    # URL & Threat Intelligence
    ENABLE_URLHAUS: bool = True
    URLHAUS_API_KEY: str | None = None
    MAX_REDIRECT_HOPS: int = 3

    # Cryptocurrency Intelligence (Public Read-Only)
    ENABLE_BLOCKSTREAM: bool = True
    BLOCKSTREAM_API_URL: str = "https://blockstream.info/api"
    MAX_CRYPTO_TRANSACTIONS_DISPLAY: int = 5

    # Geographic & Map Verification (Category 11)
    ENABLE_NOMINATIM: bool = True
    NOMINATIM_BASE_URL: str = "https://nominatim.openstreetmap.org"
    NOMINATIM_USER_AGENT: str = "FraudTrace/1.0 (osint-research)"
    NOMINATIM_TIMEOUT_SECONDS: float = 10.0
    NOMINATIM_CACHE_TTL: int = 86400
    # Map links are 100% local — enabled by default
    ENABLE_GEO_MAP_LINKS: bool = True
    # Reverse image launchers generate manual links only — enabled by default
    ENABLE_REVERSE_IMAGE_LAUNCHERS: bool = True
    # Image context aggregation is 100% local — enabled by default
    ENABLE_IMAGE_CONTEXT: bool = True

    # Email / Username / Public Social Profile Correlation (Category 12)
    ENABLE_SHERLOCK: bool = True
    SHERLOCK_TIMEOUT_SECONDS: float = 45.0
    SHERLOCK_MAX_SITES_PER_RUN: int = 10
    MAX_USERNAME_VARIANTS_PER_RUN: int = 8

    # Breach-Notification Boundary & Sensitive-Data Safety (Category 13)
    ENABLE_HIBP: bool = False
    HIBP_API_URL: str = "https://haveibeenpwned.com/api/v3"
    MAX_HIBP_QUERIES_PER_CASE: int = 5

    # Storage backend: "sqlite" (default) or "mongodb"
    STORAGE_BACKEND: str = "sqlite"
    MONGODB_URI: str | None = None
    MONGODB_DATABASE: str = "fraudtrace"
    MONGODB_CONNECT_TIMEOUT_MS: int = 5000
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: int = 5000
    MONGODB_MAX_POOL_SIZE: int = 10

    # Autonomous Investigation Branching & Adaptive Engine
    ENABLE_INVESTIGATION_BRANCHING: bool = True
    MAX_NEW_BRANCHES_PER_STEP: int = 3
    MAX_INVESTIGATION_DEPTH: int = 5
    MAX_TOTAL_TOOL_CALLS: int = 20
    MAX_ACTIVE_BRANCHES: int = 5
    MAX_CONSECUTIVE_EMPTY_STEPS: int = 3

    # Production Security, Rate Limiting & Multi-Tenant Workspace Isolation
    ADMIN_TOKEN: str | None = None
    WORKSPACE_COOKIE_SECRET: str | None = None
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_RPM: int = 30
    CORS_ALLOWED_ORIGINS: str = ""
    ENFORCE_WORKSPACE_ISOLATION: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()

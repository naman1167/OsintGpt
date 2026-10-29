"""
OpenTrace Local — Configuration & Security Settings.

Local-first, privacy-preserving configuration loaded from environment variables.
Binds to 127.0.0.1 by default with strict scan limits and secret redaction.
"""

from __future__ import annotations

import logging
import os
import sys

from pydantic_settings import BaseSettings, SettingsConfigDict

# Ensure virtualenv bin is in PATH for shutil.which inside backend subprocess runner
python_bin_dir = os.path.dirname(sys.executable)
if python_bin_dir not in os.environ.get("PATH", "").split(os.pathsep):
    os.environ["PATH"] = python_bin_dir + os.pathsep + os.environ.get("PATH", "")

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Core Application Settings
    APP_NAME: str = "OpenTrace Local"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    FRONTEND_ORIGIN: str = "http://localhost:5173"

    # Local Admin Security Token
    LOCAL_ADMIN_TOKEN: str = "opentrace-local-dev-token-2026"

    # Database Configuration (MongoDB)
    MONGODB_URI: str = "mongodb://127.0.0.1:27017"
    MONGODB_DATABASE: str = "opentrace"
    MONGODB_CONNECT_TIMEOUT_MS: int = 5000
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: int = 5000

    # Storage & Data Retention Limits
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_MB: int = 10
    RAW_RETENTION_HOURS: int = 24
    ALLOW_BILLABLE_SERVICES: bool = False

    # Gemini LLM Integration
    GEMINI_API_KEY: str | None = None
    GEMINI_CHAT_KEY: str | None = None
    GEMINI_ROUTER_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # URL, Domain and Threat Reputation
    VIRUSTOTAL_API_KEY: str | None = None
    URLSCAN_API_KEY: str | None = None
    ABUSEIPDB_API_KEY: str | None = None
    OTX_API_KEY: str | None = None

    # Public Blockchain Ledgers
    ETHERSCAN_API_KEY: str | None = None
    BLOCKCHAIR_API_KEY: str | None = None
    BTC_COM_API_KEY: str | None = None

    # Image and Web Search
    PICARTA_API_KEY: str | None = None
    BING_IMAGE_SEARCH_API_KEY: str | None = None
    BING_WEB_SEARCH_API_KEY: str | None = None
    GOOGLE_CUSTOM_SEARCH_API_KEY: str | None = None
    GOOGLE_CUSTOM_SEARCH_ENGINE_ID: str | None = None

    # Technical Phone and Email Validation
    NUMVERIFY_API_KEY: str | None = None
    VERIPHONE_API_KEY: str | None = None
    MAILBOXLAYER_API_KEY: str | None = None
    KICKBOX_API_KEY: str | None = None
    HIBP_API_KEY: str | None = None

    # Network, IP and Domain Intelligence
    IPINFODB_API_KEY: str | None = None
    IPGEOLOCATION_API_KEY: str | None = None
    WHOISXML_API_KEY: str | None = None
    IP2WHOIS_API_KEY: str | None = None
    WIGLE_API_NAME: str | None = None
    WIGLE_API_TOKEN: str | None = None

    # News and Mobile Intelligence
    MEDIASTACK_API_KEY: str | None = None
    BEVIGIL_API_KEY: str | None = None

    # Social Mapper configuration (optional — requires local repository clone)
    SOCIAL_MAPPER_REPO_PATH: str | None = None  # Absolute path to cloned social_mapper repo

    # Osintgram configuration (disabled by default — terms_restricted until manually enabled)
    OSINTGRAM_ENABLED: bool = False
    OSINTGRAM_REPO_PATH: str | None = None       # Absolute path to cloned osintgram repo
    OSINTGRAM_USERNAME: str | None = None        # Operator Instagram username (not stored in DB)
    OSINTGRAM_PASSWORD: str | None = None        # Operator Instagram password (not stored in DB)
    OSINTGRAM_HIKERAPI_TOKEN: str | None = None  # HikerAPI token if used (not stored in DB)
    OSINTGRAM_ALLOW_AUTHORIZED_SESSION: bool = False  # Must be explicitly true to use account

    # SoIG configuration (disabled by default — requires local repo clone + compatibility check)
    SOIG_ENABLED: bool = False
    SOIG_REPO_PATH: str | None = None  # Absolute path to cloned SoIG repo

    # ── New OSINT Tool Enable Flags (all disabled by default) ────────────────
    # Identity tools
    HOLEHE_ENABLED: bool = False          # Email-to-service presence (no login, no OTP)

    # Web / domain intelligence tools
    THEHARVESTER_ENABLED: bool = False    # Passive email/domain harvest
    DNSTWIST_ENABLED: bool = False        # Typosquat/lookalike domain detection
    WHATWEB_ENABLED: bool = False         # Website technology fingerprinting
    WAPPALYZER_ENABLED: bool = False      # Website tech identification
    PHOTON_ENABLED: bool = False          # Bounded public web crawler (requires auth declaration)

    # Passive asset discovery tools
    AMASS_ENABLED: bool = False           # Passive subdomain enumeration
    SUBFINDER_ENABLED: bool = False       # Passive subdomain discovery
    HTTPX_ENABLED: bool = False           # Safe HTTP metadata probe (GET/HEAD only)

    # Extended OSINT tools
    SPIDERFOOT_ENABLED: bool = False      # Broad OSINT automation (CLI/safe profiles only)
    METAGOOFIL_ENABLED: bool = False      # Public document metadata discovery

    # High-risk tools — disabled; require multiple confirmations
    NUCLEI_ENABLED: bool = False          # Authorized vuln template scanning (NOT for personal input)
    RECONNG_ENABLED: bool = False         # Modular recon framework (restricted module allowlist)
    TORBOT_ENABLED: bool = False          # Onion site discovery (requires explicit opt-in + Tor)
    HASHCAT_ENABLED: bool = False         # Offline hash audit (user-owned hashes only)

    # Per-tool result caps and timeouts
    DOMAIN_TOOL_RESULT_CAP: int = 100     # Max subdomains/results per domain tool
    CRAWLER_MAX_DEPTH: int = 2            # Photon max crawl depth
    CRAWLER_MAX_PAGES: int = 50           # Photon max pages
    SPIDERFOOT_MODULE_CAP: int = 20       # Max SpiderFoot modules per scan
    NUCLEI_TEMPLATE_CAP: int = 50         # Max Nuclei templates per authorized scan
    HASHCAT_MAX_RUNTIME_SECONDS: int = 60 # Hashcat offline audit runtime cap


    # Scan & Safety Execution Limits
    MAX_FINDINGS_PER_PROVIDER: int = 25
    MAX_EXTERNAL_PROVIDERS_PER_APPROVAL: int = 5
    LOCAL_TOOL_TIMEOUT_SECONDS: int = 30
    MAX_CONCURRENT_PROVIDER_CALLS: int = 2
    SUBPROCESS_MAX_OUTPUT_BYTES: int = 1048576  # 1MB buffer cap

    def validate_host_security(self) -> None:
        """Emits a warning if configured to listen on 0.0.0.0 outside Docker."""
        if self.HOST == "0.0.0.0" and self.ENVIRONMENT != "docker":
            logger.warning(
                "SECURITY WARNING: OpenTrace Local is configured to bind to 0.0.0.0. "
                "For privacy and security, bind to 127.0.0.1 for local host-only access."
            )


settings = Settings()
settings.validate_host_security()

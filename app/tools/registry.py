import os
import shutil
import sys
from typing import Any

from app.config import settings
from app.tools.adapters.abstract_phone_adapter import AbstractPhoneAdapter
from app.tools.adapters.bitcoin_format_adapter import BitcoinFormatAdapter
from app.tools.adapters.blockstream_esplora_adapter import BlockstreamEsploraAdapter
from app.tools.adapters.dns_domain_adapter import DNSDomainAdapter
from app.tools.adapters.ethereum_format_adapter import EthereumFormatAdapter
from app.tools.adapters.exiftool_adapter import ExifToolAdapter
from app.tools.adapters.face_quality_adapter import FaceQualityAdapter
from app.tools.adapters.hash_adapter import FileHashAdapter
from app.tools.adapters.hibp_notification_adapter import HIBPNotificationAdapter
from app.tools.adapters.hunter_adapter import HunterAdapter
from app.tools.adapters.image_context_adapter import ImageContextAdapter
from app.tools.adapters.imagehash_adapter import ImageHashAdapter
from app.tools.adapters.ipquery_adapter import IPQueryAdapter
from app.tools.adapters.libphonenumber_adapter import LibphonenumberAdapter
from app.tools.adapters.local_url_heuristics import LocalURLHeuristicsAdapter
from app.tools.adapters.map_links_adapter import MapLinksAdapter
from app.tools.adapters.networkx_graph_adapter import NetworkXGraphAdapter
from app.tools.adapters.nominatim_adapter import NominatimAdapter
from app.tools.adapters.numlookup_adapter import NumlookupAdapter
from app.tools.adapters.numverify_adapter import NumverifyAdapter
from app.tools.adapters.osintgram_adapter import OsintgramAdapter
from app.tools.adapters.phone_phonenumbers_adapter import PhonePhonenumbersAdapter
from app.tools.adapters.phoneinfoga_adapter import PhoneInfogaAdapter
from app.tools.adapters.rdap_adapter import RDAPAdapter
from app.tools.adapters.dork_executor_adapter import DorkExecutorAdapter
from app.tools.adapters.email_permutation_adapter import EmailPermutationAdapter
from app.tools.adapters.profile_bio_scraper_adapter import ProfileBioScraperAdapter
from app.tools.adapters.reverse_image_launcher import ReverseImageLauncherAdapter
from app.tools.adapters.username_variant_adapter import UsernameVariantAdapter
from app.tools.adapters.safe_dork_search_adapter import SafeDorkSearchAdapter
from app.tools.adapters.sherlock_adapter import SherlockAdapter
from app.tools.adapters.tesseract_adapter import TesseractAdapter
from app.tools.adapters.urlhaus_adapter import URLhausAdapter
from app.tools.adapters.veriphone_adapter import VeriphoneAdapter
from app.tools.adapters.wayback_machine_adapter import WaybackMachineAdapter
from app.tools.adapters.whatsapp_probe_adapter import WhatsAppProbeAdapter
from app.tools.adapters.ignorant_adapter import IgnorantAdapter
from app.tools.adapters.toutatis_adapter import ToutatisAdapter
from app.tools.adapters.crosslinked_adapter import CrossLinkedAdapter
from app.tools.adapters.holehe_adapter import HoleheAdapter
from app.tools.adapters.github_commit_recon_adapter import GitHubCommitReconAdapter
from app.tools.adapters.gravatar_adapter import GravatarAdapter
from app.tools.base import SearchProvider
from app.tools.google_cse_provider import GoogleCSEProvider
from app.tools.manual_provider import ManualProvider
from app.tools.mock_provider import MockProvider
from app.tools.osint_base import OSINTToolProvider

# Registry of verified and executable OSINT tool adapters
OSINT_ADAPTERS: dict[str, type[OSINTToolProvider]] = {
    "ipquery": IPQueryAdapter,
    "hunter_email_verifier": HunterAdapter,
    "dns_domain": DNSDomainAdapter,
    "rdap": RDAPAdapter,
    "local_url_heuristics": LocalURLHeuristicsAdapter,
    "file_hash": FileHashAdapter,
    "urlhaus_lookup": URLhausAdapter,
    "bitcoin_format": BitcoinFormatAdapter,
    "ethereum_format": EthereumFormatAdapter,
    "blockstream_esplora": BlockstreamEsploraAdapter,
    "phone_phonenumbers": PhonePhonenumbersAdapter,
    "phoneinfoga": PhoneInfogaAdapter,
    "whatsapp_probe": WhatsAppProbeAdapter,
    "ignorant": IgnorantAdapter,
    "libphonenumber": LibphonenumberAdapter,
    "abstract_phone": AbstractPhoneAdapter,
    "numverify": NumverifyAdapter,
    "numlookup": NumlookupAdapter,
    "veriphone": VeriphoneAdapter,
    "exiftool": ExifToolAdapter,
    "imagehash": ImageHashAdapter,
    "tesseract": TesseractAdapter,
    "face_quality": FaceQualityAdapter,
    "networkx_graph": NetworkXGraphAdapter,
    # Category 11: Geographic & Map Verification
    "nominatim": NominatimAdapter,
    "map_links": MapLinksAdapter,
    "reverse_image_launcher": ReverseImageLauncherAdapter,
    "image_context": ImageContextAdapter,
    # Category 12: Email / Username / Public Social Profile Correlation
    "sherlock": SherlockAdapter,
    "osintgram": OsintgramAdapter,
    "username_variants": UsernameVariantAdapter,
    "profile_bio_scraper": ProfileBioScraperAdapter,
    "email_permutation": EmailPermutationAdapter,
    # Category 13: Breach-Notification Boundary & Sensitive-Data Safety
    "hibp_notification": HIBPNotificationAdapter,
    # Dork Knowledge Base & Safe Search Chaining
    "dork_search": SafeDorkSearchAdapter,
    "dork_executor": DorkExecutorAdapter,
    # Historical Web Archive
    "wayback_machine": WaybackMachineAdapter,
    # Instagram Identity Probe (password-recovery endpoint, no login)
    "toutatis": ToutatisAdapter,
    # LinkedIn Employee Enumeration (search engine dorks, no auth)
    "crosslinked": CrossLinkedAdapter,
    # Holehe Email Account Enumeration (120+ platforms, zero auth)
    "holehe": HoleheAdapter,
    # GitHub Deep Commit Author & Repo Forensics
    "github_commit_recon": GitHubCommitReconAdapter,
    # Gravatar Identity & Avatar Probe
    "gravatar_probe": GravatarAdapter,
}


def get_search_provider() -> SearchProvider:
    """
    Returns the configured search provider instance.
    Defers to ManualProvider if search provider is unconfigured or set to 'manual'.
    """
    provider_name = settings.SEARCH_PROVIDER.lower()
    if provider_name == "mock":
        return MockProvider()
    elif provider_name == "google_cse":
        return GoogleCSEProvider()
    return ManualProvider()


def get_osint_tool_provider(name: str) -> OSINTToolProvider | None:
    """
    Instantiates and returns a verified OSINT tool adapter by name.
    Strictly returns None if the tool is unverified, catalogue-only, or blocked.
    """
    adapter_cls = OSINT_ADAPTERS.get(name)
    if adapter_cls:
        return adapter_cls()
    return None


def get_osint_tools_summary() -> list[dict[str, Any]]:
    """
    Returns sanitized discovery metadata for all registered OSINT tool adapters.
    Never exposes real API keys.
    """
    from app.tools.adapters.cache import get_osint_queries_today_count

    tools = []
    for name, adapter_cls in OSINT_ADAPTERS.items():
        adapter = adapter_cls()
        meta = adapter.metadata

        # Calculate enabled and configured states
        if name == "ipquery":
            enabled = bool(settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_IPQUERY)
            configured = True
        elif name == "hunter_email_verifier":
            enabled = bool(settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_HUNTER)
            configured = bool(settings.HUNTER_API_KEY)
        elif name == "abstract_phone":
            enabled = bool(settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_ABSTRACT_PHONE)
            configured = bool(settings.ABSTRACT_PHONE_API_KEY)
        elif name == "numverify":
            enabled = bool(settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_NUMVERIFY)
            configured = bool(settings.NUMVERIFY_API_KEY)
        elif name == "numlookup":
            enabled = bool(settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_NUMLOOKUP)
            configured = bool(settings.NUMLOOKUP_API_KEY)
        elif name == "veriphone":
            enabled = bool(settings.ENABLE_OPTIONAL_TOOLS or settings.ENABLE_VERIPHONE)
            configured = bool(settings.VERIPHONE_API_KEY)
        elif name == "urlhaus_lookup":
            enabled = bool(
                settings.ENABLE_OPTIONAL_TOOLS or getattr(settings, "ENABLE_URLHAUS", False)
            )
            configured = True  # URLhaus accepts unauthenticated queries
        elif name == "blockstream_esplora":
            enabled = bool(
                settings.ENABLE_OPTIONAL_TOOLS or getattr(settings, "ENABLE_BLOCKSTREAM", False)
            )
            configured = True
        elif name == "phoneinfoga":
            enabled = bool(
                settings.ENABLE_OPTIONAL_TOOLS or getattr(settings, "ENABLE_PHONEINFOGA", False)
            )
            phoneinfoga_exe = getattr(settings, "PHONEINFOGA_PATH", "phoneinfoga")
            venv_pi = os.path.join(os.path.dirname(sys.executable), phoneinfoga_exe)
            configured = bool(
                (os.path.isfile(venv_pi) and os.access(venv_pi, os.X_OK))
                or shutil.which(phoneinfoga_exe)
                or shutil.which("phoneinfoga")
                or os.path.isfile("/opt/homebrew/bin/phoneinfoga")
            )
        elif name == "ignorant":
            enabled = bool(
                settings.ENABLE_OPTIONAL_TOOLS or getattr(settings, "ENABLE_IGNORANT", True)
            )
            ig_exe = getattr(settings, "IGNORANT_PATH", "ignorant")
            venv_ig = os.path.join(os.path.dirname(sys.executable), ig_exe)
            configured = bool(
                (os.path.isfile(venv_ig) and os.access(venv_ig, os.X_OK))
                or shutil.which(ig_exe)
                or shutil.which("ignorant")
            )
        elif name == "whatsapp_probe":
            enabled = bool(
                settings.ENABLE_OPTIONAL_TOOLS or getattr(settings, "ENABLE_WHATSAPP_PROBE", True)
            )
            configured = True
        elif name == "osintgram":
            enabled = bool(getattr(settings, "OSINTGRAM_ENABLED", True))
            repo_path = getattr(settings, "OSINTGRAM_REPO_PATH", "")
            configured = bool(
                (repo_path and os.path.isdir(repo_path))
                or getattr(settings, "INSTAGRAM_SESSION_ID", None)
                or True  # Public GraphQL + web profile fallback always active
            )
        elif name == "tesseract":
            enabled = True
            # Supported via local tesseract binary OR Gemini Vision OCR fallback
            configured = bool(shutil.which("tesseract") or getattr(settings, "GEMINI_API_KEY", None))
        elif name in (
            "dns_domain",
            "rdap",
            "local_url_heuristics",
            "file_hash",
            "bitcoin_format",
            "ethereum_format",
            "phone_phonenumbers",
            "libphonenumber",
            "exiftool",
            "imagehash",
            "face_quality",
            "networkx_graph",
            # Local-only geo tools — always enabled
            "map_links",
            "reverse_image_launcher",
            "image_context",
            # Public / local OSINT correlation tools
            "username_variants",
            "email_permutation",
            "dork_search",
            "dork_executor",
            "profile_bio_scraper",
            "wayback_machine",
            "github_commit_recon",
            "gravatar_probe",
        ):
            # Local safe zero-external-request or public unauthenticated tools
            enabled = True
            configured = True
        elif name in ("nominatim", "sherlock"):
            enabled = bool(
                settings.ENABLE_OPTIONAL_TOOLS or getattr(settings, f"ENABLE_{name.upper()}", False)
            )
            configured = True  # No API key required; relies on Python / allowlist checks
        elif name == "toutatis":
            enabled = True  # No API key required; uses public Instagram endpoint
            configured = True
        elif name == "crosslinked":
            enabled = True  # No API key required; uses search engine dorks
            configured = True
        elif name == "holehe":
            enabled = True  # No API key required; checks 120+ platforms via public endpoints
            configured = True
        elif name == "hibp_notification":
            enabled = bool(
                settings.ENABLE_OPTIONAL_TOOLS or getattr(settings, "ENABLE_HIBP", False)
            )
            configured = bool(getattr(settings, "HIBP_API_KEY", None))
        else:
            enabled = False
            configured = False

        status = (
            "configured"
            if (configured and enabled)
            else ("disabled" if not enabled else "not_configured")
        )
        queries_today = get_osint_queries_today_count(name)

        tools.append(
            {
                "name": meta.name,
                "display_name": meta.display_name,
                "description": meta.description,
                "supported_inputs": meta.supported_inputs,
                "risk_level": meta.risk_level,
                "enabled": enabled,
                "configured": configured,
                "status": status,
                "terms_url": meta.terms_url,
                "limitations_disclaimer": meta.limitations_disclaimer,
                "queries_today": queries_today,
                "max_queries_per_run": settings.MAX_EXTERNAL_REQUESTS_PER_RUN,
            }
        )
    return tools

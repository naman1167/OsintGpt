"""
OpenTrace Local — Local Tools Registry.

Manages dynamic discovery, runtime health verification, and dispatching of local OSINT tools.
"""

from __future__ import annotations

from app.local_tools.amass import AmassAdapter
from app.local_tools.base import BaseLocalTool
from app.local_tools.dnstwist import DNSTwistAdapter
from app.local_tools.exiftool import ExifToolAdapter
from app.local_tools.hashcat import HashcatAdapter
from app.local_tools.holehe import HoleheAdapter
from app.local_tools.httpx_tool import HTTPXAdapter
from app.local_tools.maigret import MaigretAdapter
from app.local_tools.metagoofil import MetagoofilAdapter
from app.local_tools.nuclei import NucleiAdapter
from app.local_tools.osintgram import OsintgramAdapter
from app.local_tools.phoneinfoga import PhoneInfogaAdapter
from app.local_tools.photon import PhotonAdapter
from app.local_tools.reconng import ReconNgAdapter
from app.local_tools.sherlock import SherlockAdapter
from app.local_tools.social_mapper import SocialMapperAdapter
from app.local_tools.soig import SoIGAdapter
from app.local_tools.spiderfoot import SpiderFootAdapter
from app.local_tools.subfinder import SubfinderAdapter
from app.local_tools.theharvester import TheHarvesterAdapter
from app.local_tools.torbot import TorBotAdapter
from app.local_tools.wappalyzer import WappalyzerAdapter
from app.local_tools.whatweb import WhatWebAdapter
from app.schemas.provider import ProviderMetadataResponse

_LOCAL_TOOLS: dict[str, BaseLocalTool] = {
    # Baseline tools
    "exiftool":      ExifToolAdapter(),
    "sherlock":      SherlockAdapter(),
    "maigret":       MaigretAdapter(),
    "phoneinfoga":   PhoneInfogaAdapter(),
    "social_mapper": SocialMapperAdapter(),
    "osintgram":     OsintgramAdapter(),
    "soig":          SoIGAdapter(),

    # Identity tools
    "holehe":        HoleheAdapter(),

    # Web / domain intelligence
    "theharvester":  TheHarvesterAdapter(),
    "dnstwist":      DNSTwistAdapter(),
    "whatweb":       WhatWebAdapter(),
    "wappalyzer":    WappalyzerAdapter(),
    "photon":        PhotonAdapter(),

    # Passive asset discovery
    "amass":         AmassAdapter(),
    "subfinder":     SubfinderAdapter(),
    "httpx":         HTTPXAdapter(),

    # Extended OSINT
    "spiderfoot":    SpiderFootAdapter(),
    "metagoofil":    MetagoofilAdapter(),

    # High-risk / restricted / lab tools (disabled by default)
    "nuclei":        NucleiAdapter(),
    "reconng":       ReconNgAdapter(),
    "torbot":        TorBotAdapter(),
    "hashcat":       HashcatAdapter(),
}


def get_all_local_tools() -> list[BaseLocalTool]:
    """Returns all registered local tool instances."""
    return list(_LOCAL_TOOLS.values())


def get_local_tool(tool_id: str) -> BaseLocalTool | None:
    """Retrieves a specific tool adapter by its identifier."""
    return _LOCAL_TOOLS.get(tool_id.lower().strip())


def get_local_tools_metadata() -> list[ProviderMetadataResponse]:
    """Dynamically computes runtime status and capabilities of all local tools."""
    results = []
    for tool in _LOCAL_TOOLS.values():
        meta = tool.metadata
        results.append(
            ProviderMetadataResponse(
                id=meta.id,
                name=meta.name,
                category=meta.category,
                type="local_binary",
                supported_indicators=meta.supported_indicators,
                status=tool.get_status(),
                is_network_enabled=meta.is_network_enabled,
                requires_key=False,
                is_key_configured=True,
                free_tier_status=meta.free_tier_status,
                docs_url=meta.docs_url,
                terms_url=meta.terms_url,
                privacy_notes=meta.privacy_notes,
                limitations=meta.limitations,
                enabled_by_default=meta.enabled_by_default,
            )
        )
    return results

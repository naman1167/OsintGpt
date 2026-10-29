"""OpenTrace Local Tools Package."""

from app.local_tools.amass import AmassAdapter
from app.local_tools.base import BaseLocalTool, LocalToolMetadata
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
from app.local_tools.registry import (
    get_all_local_tools,
    get_local_tool,
    get_local_tools_metadata,
)
from app.local_tools.sherlock import SherlockAdapter
from app.local_tools.social_mapper import SocialMapperAdapter
from app.local_tools.soig import SoIGAdapter
from app.local_tools.spiderfoot import SpiderFootAdapter
from app.local_tools.subfinder import SubfinderAdapter
from app.local_tools.theharvester import TheHarvesterAdapter
from app.local_tools.torbot import TorBotAdapter
from app.local_tools.wappalyzer import WappalyzerAdapter
from app.local_tools.whatweb import WhatWebAdapter

__all__ = [
    "AmassAdapter",
    "BaseLocalTool",
    "DNSTwistAdapter",
    "ExifToolAdapter",
    "HashcatAdapter",
    "HoleheAdapter",
    "HTTPXAdapter",
    "LocalToolMetadata",
    "MaigretAdapter",
    "MetagoofilAdapter",
    "NucleiAdapter",
    "OsintgramAdapter",
    "PhoneInfogaAdapter",
    "PhotonAdapter",
    "ReconNgAdapter",
    "SherlockAdapter",
    "SocialMapperAdapter",
    "SoIGAdapter",
    "SpiderFootAdapter",
    "SubfinderAdapter",
    "TheHarvesterAdapter",
    "TorBotAdapter",
    "WappalyzerAdapter",
    "WhatWebAdapter",
    "get_all_local_tools",
    "get_local_tool",
    "get_local_tools_metadata",
]

#!/usr/bin/env python3
"""
OpenTrace Local — Extended Dependency Checker (18+ Tools).
Read-only. Does not install, modify, or execute any tool.

Usage:
    python tools/check_dependencies.py
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys

# Ensure virtualenv bin is in PATH for shutil.which
python_bin_dir = os.path.dirname(sys.executable)
if python_bin_dir not in os.environ.get("PATH", "").split(os.pathsep):
    os.environ["PATH"] = python_bin_dir + os.pathsep + os.environ.get("PATH", "")


def _check_binary(name: str) -> str:
    path = shutil.which(name)
    return f"present  ({path})" if path else "MISSING"


def _check_python_version() -> str:
    return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"


def _check_module(module_name: str) -> str:
    spec = importlib.util.find_spec(module_name)
    return "installed" if spec else "MISSING"


def _check_docker() -> str:
    if shutil.which("docker"):
        try:
            res = subprocess.run(
                ["docker", "info"],
                capture_output=True,
                timeout=5,
                check=False,
            )
            if res.returncode == 0:
                return "available (daemon running)"
            return "present (daemon not running)"
        except Exception:
            return "present (status unknown)"
    return "not installed"


def _get_tool_version(binary: str, version_args: list[str]) -> str:
    if not shutil.which(binary):
        return "not installed"
    try:
        res = subprocess.run(
            [binary] + version_args,
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        out = (res.stdout + res.stderr).strip()
        return out[:80] if out else "version unknown"
    except Exception as e:
        return f"error: {e}"


def _check_repo_path(env_var: str, marker_file: str) -> str:
    path = os.environ.get(env_var)
    if not path:
        return f"NOT SET ({env_var} env var missing)"
    if not os.path.isdir(path):
        return f"MISSING (directory not found: {path})"
    if not os.path.isfile(os.path.join(path, marker_file)):
        return f"INCOMPLETE (missing {marker_file} in {path})"
    return f"present  ({path})"


def main() -> None:
    print("=" * 70)
    print("  OpenTrace Local — Extended OSINT Tool Dependency Status Report")
    print("=" * 70)
    print()

    # ── Group A: Personal / Public Identity Signal Tools ──────────
    print("━" * 50)
    print("Group A: Personal & Public-Identity Signal Tools")
    print("━" * 50)

    # 1. ExifTool
    exif = shutil.which("exiftool")
    print(f"ExifTool (offline metadata):       {'present  (' + exif + ')' if exif else 'MISSING'}")

    # 2. Sherlock
    sherlock = shutil.which("sherlock")
    print(f"Sherlock (username finder):        {'present  (' + sherlock + ')' if sherlock else 'MISSING'}")

    # 3. Maigret
    maigret = shutil.which("maigret")
    print(f"Maigret (username dossier):        {'present  (' + maigret + ')' if maigret else 'MISSING'}")

    # 4. Holehe
    holehe = shutil.which("holehe")
    print(f"Holehe (email presence):           {'present  (' + holehe + ')' if holehe else 'MISSING'}")

    # 5. Metagoofil
    metagoofil = shutil.which("metagoofil")
    print(f"Metagoofil (public doc metadata):  {'present  (' + metagoofil + ')' if metagoofil else 'MISSING'}")
    print()

    # ── Group B: Public Web & Domain Intelligence Tools ───────────
    print("━" * 50)
    print("Group B: Public Web & Domain Intelligence Tools")
    print("━" * 50)

    # 6. theHarvester
    theharvester = shutil.which("theharvester")
    print(f"theHarvester (passive email/host): {'present  (' + theharvester + ')' if theharvester else 'MISSING'}")

    # 7. SpiderFoot
    spiderfoot = shutil.which("spiderfoot")
    print(f"SpiderFoot (OSINT automation):     {'present  (' + spiderfoot + ')' if spiderfoot else 'MISSING'}")

    # 8. DNSTwist
    dnstwist = shutil.which("dnstwist")
    print(f"DNSTwist (lookalike domains):      {'present  (' + dnstwist + ')' if dnstwist else 'MISSING'}")

    # 9. WhatWeb
    whatweb = shutil.which("whatweb")
    print(f"WhatWeb (tech fingerprint):        {'present  (' + whatweb + ')' if whatweb else 'MISSING'}")

    # 10. Wappalyzer
    wappalyzer = shutil.which("wappalyzer")
    print(f"Wappalyzer (tech identifier):      {'present  (' + wappalyzer + ')' if wappalyzer else 'MISSING'}")

    # 11. Photon
    photon = shutil.which("photon")
    print(f"Photon (bounded web crawler):      {'present  (' + photon + ')' if photon else 'MISSING'}")
    print()

    # ── Group C: Passive Domain & Asset Discovery ─────────────────
    print("━" * 50)
    print("Group C: Passive Domain & Asset Discovery")
    print("━" * 50)

    # 12. Amass
    amass = shutil.which("amass")
    print(f"Amass (passive asset discovery):   {'present  (' + amass + ')' if amass else 'MISSING'}")

    # 13. Subfinder
    subfinder = shutil.which("subfinder")
    print(f"Subfinder (subdomain discovery):   {'present  (' + subfinder + ')' if subfinder else 'MISSING'}")
    print()

    # ── Group D: HTTP Metadata ────────────────────────────────────
    print("━" * 50)
    print("Group D: HTTP Metadata")
    print("━" * 50)

    # 14. ProjectDiscovery HTTPX
    httpx = shutil.which("httpx")
    print(f"HTTPX (safe HTTP metadata):        {'present  (' + httpx + ')' if httpx else 'MISSING'}")
    print()

    # ── Group E: Authorized Vulnerability Testing ─────────────────
    print("━" * 50)
    print("Group E: Authorized Vulnerability Testing (Disabled by Default)")
    print("━" * 50)

    # 15. Nuclei
    nuclei = shutil.which("nuclei")
    nuclei_en = os.environ.get("NUCLEI_ENABLED", "false").lower() == "true"
    print(f"Nuclei (vuln template scanner):    {'present  (' + nuclei + ')' if nuclei else 'MISSING'}")
    print(f"  status:                          {'enabled (requires 2x auth)' if nuclei_en else 'disabled (default)'}")
    print()

    # ── Group F: Specialized / High-Risk / Lab Tools ──────────────
    print("━" * 50)
    print("Group F: Specialized / Restricted / Lab Tools (Disabled by Default)")
    print("━" * 50)

    # 16. Recon-ng
    reconng = shutil.which("recon-ng")
    print(f"Recon-ng (modular recon):          {'present  (' + reconng + ')' if reconng else 'MISSING'}")

    # 17. TorBot
    print(f"TorBot (onion discovery):          MISSING (experimental / disabled by default)")

    # 18. Hashcat
    hashcat = shutil.which("hashcat")
    print(f"Hashcat (offline hash audit):      {'present  (' + hashcat + ')' if hashcat else 'MISSING'}")
    print()

    # ── Group G: Additional Modular Adapters ──────────────────────
    print("━" * 50)
    print("Group G: Additional Adapters (Phone, Instagram, Social)")
    print("━" * 50)
    pif = shutil.which("phoneinfoga")
    print(f"PhoneInfoga (phone OSINT):         {'present  (' + pif + ')' if pif else 'MISSING (Docker fallback)'}")
    print(f"Social Mapper (face match repo):   {_check_repo_path('SOCIAL_MAPPER_REPO_PATH', 'social_mapper.py')}")
    print(f"Osintgram (Instagram session):     {_check_repo_path('OSINTGRAM_REPO_PATH', 'main.py')}")
    print(f"SoIG (Instagram public repo):      {_check_repo_path('SOIG_REPO_PATH', 'main.py')}")
    print()

    print("=" * 70)
    print("  Installation Reference by Language/Package Manager:")
    print("  • Python: pip install sherlock-project maigret holehe theHarvester dnstwist photon metagoofil recon-ng spiderfoot")
    print("  • Go:     go install -v github.com/owasp-amass/amass/v4/...@latest")
    print("            go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest")
    print("            go install -v github.com/projectdiscovery/httpx/cmd/httpx@latest")
    print("            go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest")
    print("  • Ruby:   gem install whatweb")
    print("  • Node:   npm install -g wappalyzer-cli")
    print("  • System: brew install exiftool phoneinfoga hashcat")
    print("=" * 70)


if __name__ == "__main__":
    main()

# OpenTrace Local — Integrated OSINT Tool Matrix

This document provides a comprehensive capability and security matrix for all integrated OSINT tools within OpenTrace Local.

---

## 1. Complete Tool Matrix

| Tool | Category | Supported Inputs | Network Mode | Default Status | Authorization Gate | License | Primary Purpose |
|---|---|---|---|---|---|---|---|
| **ExifTool** | `image`, `file` | `image_file`, `file_hash` | Offline (Zero Network) | ✅ Enabled | No | Artistic / GPL-1.0+ | Extract EXIF metadata, camera specs, timestamps, GPS, hashes |
| **Sherlock** | `username` | `username`, `instagram_username` | Public Web Requests | ✅ Enabled | No | MIT | Fast exact public username search across social platforms |
| **Maigret** | `username` | `username`, `instagram_username` | Public Web Requests | ✅ Enabled | No | GPL-3.0 | Public username dossier & profile link discovery |
| **Holehe** | `email` | `email` | Public Web Requests | 🔴 Disabled | No | AGPL-3.0 | Checks email service-presence (no login/OTP/reset) |
| **theHarvester** | `domain`, `email` | `domain`, `email` | Passive OSINT (Search/CT) | 🔴 Disabled | Yes (domain declaration) | GPL-2.0 | Passive public emails, hosts, subdomains discovery |
| **DNSTwist** | `domain` | `domain` | Passive DNS resolution | 🔴 Disabled | Yes (assessed domain) | Apache-2.0 | Typosquatting and lookalike domain detection |
| **WhatWeb** | `url` | `url`, `domain` | Safe HTTP GET (Aggression 1) | 🔴 Disabled | Yes | GPL-2.0 | Website technology stack and server fingerprinting |
| **Wappalyzer** | `url` | `url`, `domain` | Safe HTTP GET | 🔴 Disabled | Yes | Open Source CLI | Technology identification (deduplicated with WhatWeb) |
| **Amass** | `domain` | `domain` | Passive OSINT (`-passive`) | 🔴 Disabled | Yes (domain declaration) | Apache-2.0 | Passive subdomain and asset enumeration |
| **Subfinder** | `domain` | `domain` | Passive OSINT (`-silent`) | 🔴 Disabled | Yes (domain declaration) | MIT | Fast passive subdomain discovery (canonical deduplication) |
| **HTTPX** | `url` | `url`, `domain` | Safe HTTP GET/HEAD | 🔴 Disabled | Yes (SSRF validated) | MIT | Status code, title, content-type, TLS & header probe |
| **Photon** | `url` | `url`, `domain` | Bounded Crawler (Depth ≤ 2) | 🔴 Disabled | Yes (authorized domain) | GPL-3.0 | Public URL/email crawling (same-domain, stops on CAPTCHA) |
| **SpiderFoot** | `domain`, `email`, `ip` | `domain`, `email`, `username`, `ip` | Passive Profiles Only | 🔴 Disabled | Yes | MIT | Broad OSINT automation (CLI safe profiles only) |
| **Metagoofil** | `domain` | `domain` | Passive Doc Search + ExifTool | 🔴 Disabled | Yes (domain declaration) | GPL-2.0 | Publicly indexed document metadata (email fields redacted) |
| **Nuclei** | `security` | `domain`, `url` (ONLY) | Vulnerability Template Scan | 🔴 Disabled | Yes (2x confirmation) | MIT | Authorized security testing (info/low templates only, hard-blocked for personal inputs) |
| **Recon-ng** | `domain` | `domain`, `email`, `username` | Restricted Module Allowlist | 🔴 Disabled | Yes | GPL-3.0 | Modular recon (passive CT and WHOIS modules only) |
| **TorBot** | `url` | `url` | Onion Network Discovery | 🔴 Disabled | Yes (explicit Tor opt-in) | GPL-3.0 | Experimental onion metadata discovery (no illegal content) |
| **Hashcat** | `file_hash` | `file_hash` | Offline Only (No Network) | 🔴 Disabled | Yes (ownership declaration) | MIT | Offline hash type identification (user-owned hashes/CTF only) |
| **PhoneInfoga** | `phone` | `phone` | Public Metadata / Numverify | 🔴 Disabled | No | GPL-3.0 | Public carrier & format metadata (+91 Indian & international) |
| **Social Mapper**| `image` | `image_file`, `username` | Operator Browser Session | 🔴 Disabled | Yes | Custom Open Source | Public visual correlation (requires local Firefox session) |
| **Osintgram** | `instagram` | `username`, `url` | Operator Authorized Session | 🔴 Disabled | Yes (Terms Restricted) | GPL-3.0 | Instagram metadata analysis (operator-authenticated) |
| **SoIG** | `instagram` | `instagram_username`, `username` | Public Instagram Web | 🔴 Disabled | No | MIT | Public profile & post metadata (no login, no cookies) |

---

## 2. Invariants & Policy Guarantees

1. **Zero Legal Identity Claims (`identity_claim=False`)**:
   Every finding strictly maintains `identity_claim=False`. Finding a matching handle, public email, or phone format is labeled `possible_lead` or `observed`, never proof of legal identity or culpability.

2. **No CAPTCHA Bypass or Evading Protections**:
   If an external service presents a CAPTCHA, 429 Rate Limit, or Login Wall, the tool immediately pauses and marks the source as `rate_limited` or `blocked_by_challenge`. No proxy rotation or automated CAPTCHA solvers are used.

3. **No Private Account Access**:
   Private profiles, DMs, hidden friend lists, and 2FA-protected resources are never accessed.

4. **Offline Evidence Protection**:
   Images and uploaded evidence files are processed strictly offline by default (e.g. ExifTool). Outbound requests only occur in `Local-tools scan` or `Approved external scan` modes.

5. **Safe Subprocess Runner (`shell=False`)**:
   All local binary and CLI tool invocations use `asyncio.create_subprocess_exec` with an allowlisted binary list, sanitized arguments, timeouts, output buffer caps (1MB), and temporary directory lifecycle cleanup.

---

## 3. Installation Guide

### Python Tools
```bash
pip install sherlock-project maigret holehe theHarvester dnstwist photon metagoofil recon-ng spiderfoot
```

### Go Tools
```bash
go install -v github.com/owasp-amass/amass/v4/...@latest
go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest
go install -v github.com/projectdiscovery/httpx/cmd/httpx@latest
go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest
```

### Ruby & Node Tools
```bash
gem install whatweb
npm install -g wappalyzer-cli
```

### System Binaries (macOS / Linux)
```bash
# macOS
brew install exiftool phoneinfoga hashcat

# Linux (Debian/Ubuntu)
sudo apt-get install libimage-exiftool-perl hashcat
```

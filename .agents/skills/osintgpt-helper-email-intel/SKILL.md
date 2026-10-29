---
name: osintgpt-helper-email-intel
description: >-
  Email intelligence, breach correlation, and gateway reconnaissance engine for OsintGpt.
  Performs Holehe 120+ platform probes, Gravatar hash queries, corporate email permutation
  inference, disposable email detection, and SPF/DKIM/MX mail hygiene analysis.
  Triggers on: 'email osint', 'email recon', 'holehe', 'email lookup', 'check email',
  'email breach', 'investigate email', or when processing email selectors in OsintGpt.
domain: osint
composable: true
---

# osintgpt-helper-email-intel

An email address is the central hub of digital identity. It anchors subscriptions, authentications, financial gateways, and corporate communications. In OsintGpt, this skill governs the automated discovery and correlation of email intelligence.

---

## 1. Tactical Workflow

```mermaid
flowchart TD
    A["Raw Email Input"] --> B["Normalization & Syntax Validation"]
    B --> C["MX & DNS Infrastructure Audit"]
    B --> D["Holehe 120+ Platform Gateway Probes"]
    B --> E["Gravatar & Avatar Hash Recon"]
    B --> F["Breach Directory & Leak Correlation"]
    
    C --> G["Corporate vs Disposable Classification"]
    D --> H["Platform Matrix & Registered Accounts"]
    E --> I["Profile Images & Linked Handles"]
    F --> J["Historical Exposure & Password Patterns"]
    
    G & H & I & J --> K["Normalized OsintGpt Evidence JSON"]
```

---

## 2. Normalization & Provider Quirks

1. **Gmail**:
   - Periods in the username are ignored: `john.doe@gmail.com` == `johndoe@gmail.com`.
   - Plus addressing routes to the root mailbox: `johndoe+news@gmail.com` -> `johndoe@gmail.com`.
   - `googlemail.com` is synonymous with `gmail.com`.
2. **Microsoft Outlook / Hotmail**:
   - Supports aliases. Does not ignore dots.
3. **Corporate Domains**:
   - Extract local part to deduce corporate username convention: `first.last`, `flast`, `firstl`.

---

## 3. MX & Infrastructure Verification

Execute passive DNS checks before any active probes:
```bash
# Check Mail Exchange records
dig +short MX target-domain.com

# Check SPF records for authorized sending servers and third-party SaaS tools
dig +short TXT target-domain.com | grep "v=spf1"

# Check DMARC policy
dig +short TXT _dmarc.target-domain.com
```

**Intelligence Yield from SPF/DMARC:**
- Included SPF mechanisms frequently reveal corporate software (e.g., `include:sendgrid.net`, `include:mailgun.org`, `include:_spf.google.com`, `include:spf.protection.outlook.com`).

---

## 4. Holehe 120+ Service Probe Execution

Holehe inspects password reset and signup flows across 120+ platforms (including Spotify, Twitter, Office365, Freelancer, Firefox, Pinterest, Replit, Twitch).

### OsintGpt Execution Standard:
```bash
# Required CLI argument ordering: flags first, positional email at the very end
holehe --only-used --no-color --no-clear target@domain.com
```

### Python Programmatic Adapter Blueprint:
```python
import asyncio
import json
import re

async def run_holehe(email: str) -> dict:
    cmd = ["holehe", "--only-used", "--no-color", "--no-clear", email]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await proc.communicate()
    output = stdout.decode("utf-8", errors="ignore")
    
    found_platforms = []
    # Holehe outputs lines like: [x] twitter.com: Email exists
    for line in output.splitlines():
        if "[+]" in line or "Email used" in line or "[x]" in line:
            parts = line.strip().split()
            platform = parts[1].replace(":", "") if len(parts) > 1 else "unknown"
            found_platforms.append(platform)
            
    return {
        "email": email,
        "platforms_registered": found_platforms,
        "count": len(found_platforms),
        "raw_output": output
    }
```

---

## 5. Gravatar Avatar & Profile Forensics

Gravatar hashes email addresses using MD5 (and SHA256):
```python
import hashlib
import requests

def query_gravatar(email: str):
    norm_email = email.strip().lower()
    email_md5 = hashlib.md5(norm_email.encode("utf-8")).hexdigest()
    email_sha256 = hashlib.sha256(norm_email.encode("utf-8")).hexdigest()
    
    url = f"https://en.gravatar.com/{email_md5}.json"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    
    resp = requests.get(url, headers=headers, timeout=5)
    if resp.status_code == 200:
        data = resp.json()
        entry = data.get("entry", [{}])[0]
        return {
            "exists": True,
            "profile_url": entry.get("profileUrl"),
            "display_name": entry.get("displayName"),
            "photos": [p.get("value") for p in entry.get("photos", [])],
            "hash_md5": email_md5,
            "hash_sha256": email_sha256
        }
    return {"exists": False, "hash_md5": email_md5}
```

---

## 6. Output Contract for OsintGpt

The evidence must be normalized into standard OsintGpt Evidence format:
```json
{
  "selector": "target@domain.com",
  "type": "email",
  "confidence": "CONFIRMED",
  "findings": {
    "provider": "Google Workspace",
    "disposable": false,
    "registered_services": ["spotify", "twitter", "office365", "github"],
    "avatar_discovered": "https://gravatar.com/avatar/...",
    "associated_handles": ["target_dev", "target99"]
  }
}
```

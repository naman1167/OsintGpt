---
name: osintgpt-helper-instagram-telemetry
description: >-
  Instagram intelligence, Toutatis integration, account recovery masking analysis,
  avatar forensics, and perimeter metadata extraction for OsintGpt.
  Triggers on: 'instagram osint', 'toutatis', 'instagram recon', 'ig osint', 'instagram recovery',
  'instagram lookup', or when analyzing Instagram accounts in OsintGpt.
domain: osint
composable: true
---

# osintgpt-helper-instagram-telemetry

Instagram enforces strict rate-limiting, session walls, and anti-scraping controls. Defensive OSINT on Instagram targets the **perimeter**: public API endpoints, recovery flows, mobile web gateways, and unauthenticated metadata.

---

## 1. Password Reset & Recovery Endpoint Forensics

When an account recovery is initiated for a handle, Instagram reveals partially masked verification coordinates:

- **Masked Phone**: `+XX *******89` or `+91 *******412`
  - Reveals country dialing code (+91, +1, +44)
  - Reveals the exact last 2-4 digits of the registered mobile number
  - Can be correlated with candidate phone numbers gathered from PhoneInfoga or Truecaller
- **Masked Email**: `n******i@g****.com`
  - Reveals initial letter and ending letter of username
  - Reveals email domain provider (e.g., `g****.com` -> Gmail, `y****.com` -> Yahoo, `o****.com` -> Outlook)
  - Length of asterisks approximates length of the local part

### Defensive Execution via Toutatis:
```bash
# Running Toutatis CLI
toutatis -u target_username -s "sessionid_optional"
```

### Programmatic Python Recovery Extraction:
```python
import httpx
import re

async def probe_instagram_recovery(username: str) -> dict:
    url = f"https://www.instagram.com/api/v1/users/web_profile_info/?username={username}"
    headers = {
        "x-ig-app-id": "936619743392459",
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15"
    }
    
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(url, headers=headers, timeout=8.0)
            if resp.status_code == 200:
                user = resp.json().get("data", {}).get("user", {})
                return {
                    "exists": True,
                    "id": user.get("id"),
                    "full_name": user.get("full_name"),
                    "biography": user.get("biography"),
                    "external_url": user.get("external_url"),
                    "is_private": user.get("is_private"),
                    "is_verified": user.get("is_verified"),
                    "profile_pic_url_hd": user.get("profile_pic_url_hd")
                }
        except Exception as e:
            return {"error": str(e)}
    return {"exists": False}
```

---

## 2. Avatar Forensics & High-Res Inspection

Instagram compresses profile photos in the web UI, but the API exposes the uncompressed HD URL (`profile_pic_url_hd`):
1. **Visual Inspection**:
   - Extract text from badges, logos, uniforms, event lanyards.
   - Run EXIF check on any mirrored photos found across web archives.
2. **Reverse Image Search**:
   - Query the extracted avatar URL against Google Lens, Yandex Images, and TinEye to discover unlinked LinkedIn, Twitter, or dating profiles.

---

## 3. Bio & External Link Decomposition

Instagram bios are high-density lead generators:
- **Linktree / Beacons / Bio.fm**: Contains direct links to Spotify playlists, TikTok, YouTube, personal websites, and PayPal/Venmo handles.
- **Tagged Accounts**: Often tag secondary accounts (`backup: @user2`), partner accounts, employer handles, or business pages.
- **Contact Details**: Public email and phone buttons exposed on Professional/Creator accounts.

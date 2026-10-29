---
name: osintgpt-helper-social-recon
description: >-
  Social media reconnaissance, 400+ platform username enumeration, soft-404 rejection,
  profile metadata validation, handle mutation, and brand card generation for OsintGpt.
  Triggers on: 'social osint', 'username search', 'sherlock', 'whatsmyname', 'maigret',
  'find username', 'social profiles', 'handle lookup', or when investigating social handles in OsintGpt.
domain: osint
composable: true
---

# osintgpt-helper-social-recon

Username enumeration maps a subject's digital footprint across hundreds of social networks, developer hubs, gaming communities, and dating applications. In OsintGpt, this skill governs multi-engine username matching, profile validation, and interactive brand card generation.

---

## 1. Investigation Architecture

```mermaid
flowchart TD
    A["Target Handle / Pseudonym"] --> B["Handle Normalization & Variant Mutation"]
    B --> C["Registry Query: Sherlock (400+) & WhatsMyName"]
    C --> D["HTTP Response Validation & Soft-404 Filtering"]
    D --> E["Deep Profile Scraping: Bio, Avatar, Timestamp"]
    E --> F["Interactive SVG Brand Card Generation"]
    F --> G["Live Recon Hub Synchronization"]
```

---

## 2. Preventing False Positives (Soft-404 Detection)

Many websites return HTTP 200 for user profiles that do not exist (redirecting to home, returning a "User not found" page, or serving generic search results).

### Rules for Validating a Profile:
1. **Status Code Check**: Must be HTTP 200 (not 301, 302, 404, or 410).
2. **Error Message Rejection**: Body MUST NOT contain:
   - `"User not found"`, `"Account suspended"`, `"Page does not exist"`
   - `"Join to view this profile"`, `"Sign up to see photos"`
   - Generic landing page copy.
3. **Handle Reflection**: The requested handle MUST be present in the HTML page (in title, URL meta tag, or bio element).
4. **Content Density**: Profile pages have structured metadata (follower count, post count, join date).

---

## 3. Sherlock & WhatsMyName Integration

### Running Sherlock in OsintGpt:
```bash
# Recommended execution parameters: timeout 10s, output to stdout/json
python -m sherlock --timeout 10 --print-found --nsfw target_username
```

### Programmatic Python Adapter Blueprint:
```python
import asyncio
import json
import httpx

async def check_platform(client: httpx.AsyncClient, name: str, site_data: dict, username: str):
    url = site_data["uri_check"].format(account=username)
    error_type = site_data.get("e_type", "status_code")
    
    try:
        resp = await client.get(url, timeout=6.0, follow_redirects=True)
        if error_type == "status_code" and resp.status_code == 200:
            return {"platform": name, "url": url, "confirmed": True}
        elif error_type == "message" and resp.status_code == 200:
            if site_data["e_message"] not in resp.text:
                return {"platform": name, "url": url, "confirmed": True}
    except Exception:
        pass
    return None
```

---

## 4. Username Mutation Patterns

Subjects rarely use a single handle across all platforms. When a direct hit is found, generate and test known variations:

| Strategy | Pattern | Example for `naman` |
| :--- | :--- | :--- |
| **Prefixes** | `the_{handle}`, `real_{handle}`, `iam_{handle}` | `the_naman`, `real_naman`, `iam_naman` |
| **Suffixes** | `{handle}_official`, `{handle}_dev`, `{handle}_in` | `naman_dev`, `naman_in`, `naman_official` |
| **Year / Number** | `{handle}99`, `{handle}01`, `{handle}2024` | `naman99`, `naman2024` |
| **Punctuation** | `{h.a.n.d.l.e}`, `{first}_{last}`, `{first}.{last}` | `naman.sethi`, `naman_sethi` |

---

## 5. Visual Brand Card Output Specification

When discovered in OsintGpt, accounts must render as interactive brand cards with clickable redirect links and SVG platform icons:

```html
<a href="https://instagram.com/target_handle" target="_blank" rel="noopener noreferrer" class="social-brand-card">
  <div class="social-card-top">
    <div class="social-card-icon" style="color: #E1306C">
      <!-- Platform SVG -->
    </div>
    <span class="social-card-badge">VERIFIED</span>
  </div>
  <div class="social-card-info">
    <div class="social-card-platform">Instagram</div>
    <div class="social-card-handle">@target_handle</div>
    <div class="social-card-link-hint">Open Profile ↗</div>
  </div>
</a>
```

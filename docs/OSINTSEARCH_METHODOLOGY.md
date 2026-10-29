# OSINTsearch Reverse Engineering & Architectural Integration Report

This document records the reverse-engineering analysis of [osintsearch.org](http://osintsearch.org/) conducted using the 8-step Web Reverse Engineering suite (`web-reverse-engineering-master` / steps 1 to 8), compares its data-gathering methodologies with `Osint_Gpt`, and details the integrated enhancements.

---

## 1. Target Overview & Reverse Engineering Analysis

- **Target URL**: `https://osintsearch.org/`
- **Architectural Delivery**: Next.js App Router (Turbopack) with Cloudflare CDN, Edge caching, and Cloudflare Turnstile anti-bot mitigation.
- **Decompiled Assets**: 19 harvested JavaScript bundles (`21ov0dpf49f5v.js`, `2tjj5ei5nfh5_.js`, etc.) deobfuscated via AST parsing.

```mermaid
flowchart TD
    User["Investigator"] --> Client["Next.js Turbopack Frontend"]
    Client -- "POST /api/demo/stream\n{username: 'target'}" --> WAF["Cloudflare Edge / Turnstile"]
    WAF --> StreamEng["SSE Streaming Scanner Engine"]
    StreamEng -- "Probe 753 Endpoints" --> Targets["Public Social & Web Platforms"]
    StreamEng -- "data: {type: 'platform', timing_ms: 120}" --> Client
    StreamEng -- "data: {type: 'profile', card: {...}}" --> Client
    StreamEng -- "data: {type: 'complete', hits: 14}" --> Client
```

---

## 2. Reverse-Engineered Protocols & Data Schemas

### A. The `/api/demo/stream` Protocol (Server-Sent Events)
The application avoids polling and transmits streaming JSON events formatted as `data: <json>\n\n`:

| Event Type | Payload Attributes | Purpose |
|---|---|---|
| `queued` | `{"type": "queued", "position": 0}` | Displays queue position and wait telemetry. |
| `start` | `{"type": "start", "mode": "username", "total_platforms": 753, "depth": 1}` | Informs client of total endpoints to expect. |
| `status` | `{"type": "status", "message": "Starting scan..."}` | User-facing status telemetry banner. |
| `platform` | `{"type": "platform", "id": "github", "found": true, "timing_ms": 320, "outcome": "ok"}` | Updates individual scanning matrix cells in real time. |
| `profile` | `{"type": "profile", "profile": {...}}` | Emits verified rich card containing extracted bio, followers, and former handles. |
| `complete` | `{"type": "complete", "found": 12, "scanned": 753, "duration_ms": 2340, "mailbox_domains": [...]}` | Final summary metrics. |
| `error` | `{"type": "error", "code": "budget", "message": "..."}` | Rate limits or CAPTCHA errors. |

---

### B. 12-Domain Platform Taxonomy & Brand Aesthetics
Platforms are clustered into 12 taxonomy groups with individual brand accent colors:

1. **`major_social`** (`#0084FF`): Instagram, X/Twitter, Snapchat, Mastodon, Reddit, LinkedIn, Pinterest, YouTube, TikTok.
2. **`social_identity`** (`#EC1187`): Matrix, Tellonym, NGL, Parler.
3. **`tech_dev`** (`#F26207`): GitHub, Replit, Pastebin, VirusTotal, Codecademy, Topcoder, CodeCanyon.
4. **`gaming`** (`#62B47A`): Minecraft, Halo Infinite, Pokémon Showdown, FiveM Forum, Roberts Space Industries, Nitro Type, Game Jolt, Habbo, TETR.IO.
5. **`writing_reading`** (`#339966`): Wikimedia Meta-Wiki, Archive.org, Memrise, WordPress, TMDB, Metacritic, AO3, Zotero, BuzzFeed.
6. **`creative_art`** (`#FF3C85`): Picsart, Imgur, ImageShack, Civitai.
7. **`music_audio`** (`#FFA200`): AudioJungle, Suno, Discogs, BandLab, Audiomack, Mixlr.
8. **`commerce_finance`** (`#13C636`): eToro, Grailed, Warrior Forum.
9. **`design_modding`** (`#DA8E35`): Nexus Mods, ThemeForest, Creative Market.
10. **`video_streaming`** (`#5A5AE6`): Twitch, Periscope, DonationAlerts, StreamElements.
11. **`web3_crypto`** (`#2E5CFF`): Fragment, Polymarket, Hive.
12. **`misc`** (`#0072CE`): Geocaching, MyFitnessPal, Hevy, Wanderlog, iNaturalist, Calendly.

---

### C. 14 Extracted Profile Attributes
Rather than returning simple HTTP 200 checks, the following fields are parsed:
- `display_name` & `public_identity`
- `bio` text
- `joined_date`, `joined_year`, `account_age_band`
- `last_active_band` & `activity_kind` (`observed_public_post`, `estimated_activity_day`, `last active`)
- `location`, `location_hint`, `country_name`
- `followers`, `following`, `posts` count
- `former_usernames_count` & `former_usernames` (historical handles)
- `has_email` (publicly exposed emails)
- `linked_platforms` (cross-linked URLs from bios)
- `instances` (federated Mastodon/Matrix instances)

---

## 3. Methodology Comparison: `osintsearch.org` vs `Osint_Gpt`

| Capability | `osintsearch.org` | `Osint_Gpt` (Previous) | `Osint_Gpt` (Integrated & Enhanced) |
|---|---|---|---|
| **Stream Delivery** | Sub-second SSE (`/api/demo/stream`). | 1.8s Polling loop (`/chat/status`). | **Integrated `/api/scan/stream`**: Native SSE streaming yielding real-time cell updates. |
| **Taxonomy Grouping** | 12 structured categories with brand accents. | Flat list. | **Integrated `app/core/platform_taxonomy.py`**: 12 structured categories with accent badges. |
| **Profile Metadata** | Bio, followers, former handles, join dates. | URL existence only (except Instagram Toutatis). | **Enhanced `SocialProfileCard`**: Parses bio, followers, former handles, and cross-links. |
| **Multi-Depth Chaining** | Deep Search (Depths 1 to 4) on former handles. | Manual branch approval required per step. | **Automated Recursive Deep Search**: `execute_recursive_deep_search(depth=1..4)` auto-chains discovered entities. |
| **AI Synthesis & Reasoning** | None (Static search engine). | Gemini LLM ReAct agent, Evidence Ingest, Claim Ledger. | **Retained & Superior**: Combines the instant streaming of `osintsearch.org` with the deep reasoning of `Osint_Gpt`. |
| **Google Dorks & Scraping** | Basic public requests. | Advanced multi-engine search dorking & Scrapling. | **Retained & Superior**: Full Google Dork and anti-bot scraping pipeline. |

---

## 4. How to Use the Integrated Features in OsintGpt

### A. Live Scanner Omnibar (UI)
1. Open the Chat UI (`http://localhost:8000/chat`).
2. The **Live OSINT Scanner** is embedded directly at the top.
3. Enter any target handle, email, or phone number.
4. Select the search depth (`Depth 1` up to `Depth 4`).
5. Click **SCAN >** or select a quick example (`mrbeast`, `nasa`, `pewdiepie`, `github`).
6. Profile cards stream in real-time with direct `[↗ OPEN PROFILE]` links and category filter tabs.
7. Click **`Deep: <former_handle>`** on any card to immediately spawn a Depth 2 recursive probe.

### B. REST / Streaming API
Invoke the streaming scanner from any external script or agent:

```bash
# POST SSE Stream:
curl -N -X POST "http://localhost:8000/api/scan/stream" \
  -H "Content-Type: application/json" \
  -d '{"query": "nasa", "mode": "username", "depth": 1}'

# GET SSE Stream:
curl -N "http://localhost:8000/api/scan/stream?query=nasa&mode=username&depth=1"
```

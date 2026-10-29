---
name: osintgpt-helper-correlation-dossier
description: >-
  Recursive entity correlation, multi-hop lead chaining, confidence level scoring,
  and actionable executive intelligence dossier compilation for OsintGpt.
  Triggers on: 'osint dossier', 'intelligence report', 'correlate leads', 'generate report',
  'case briefing', 'chain leads', or when compiling final investigation findings in OsintGpt.
domain: osint
composable: true
---

# osintgpt-helper-correlation-dossier

Raw tool output is noise; correlated intelligence is signal. This skill governs the recursive linking of discovered clues, confidence scoring, and compilation into executive briefings free from preachy disclaimers or speculative filler.

---

## 1. Recursive Graph Chaining ("Viral Discovery")

```mermaid
graph LR
    A["Initial Clue: Email"] --> B["Holehe: Spotify & Twitter"]
    B --> C["Username Extracted: @target_dev"]
    C --> D["Sherlock: GitHub & Keybase"]
    D --> E["Commit History: Personal Name & Alternate Email"]
    E --> F["Domain Recon: Personal Blog"]
    F --> G["WHOIS: Registrant Phone Number"]
    G --> H["PhoneInfoga: Telecom Carrier & Circle"]
```

### Chaining Rules:
1. **Never Stop at Layer 1**: When a tool produces a secondary selector (email in a git commit, handle in a bio, carrier for a phone number), recursively submit it as a new probe lead.
2. **Cap Hop Depth**: Limit automatic recursive hops to depth 3 to avoid infinite rabbit holes.
3. **Deduplicate Selectors**: Track an in-memory set of visited selectors to prevent cyclical scans.

---

## 2. Confidence Level Assessment Matrix

Every finding must carry an objective confidence tag:

| Level | Criteria | Example |
| :--- | :--- | :--- |
| **CONFIRMED** | Direct cryptographic match or authenticated API confirmation | Holehe confirms email exists on Twitter, GitHub API returns profile data |
| **PROBABLE** | Strong correlation with multiple matching secondary attributes | Same username found on Reddit with matching location and bio text |
| **POSSIBLE** | Alphanumeric match without secondary corroboration | Common username found on a forum with zero posts or avatar |
| **NOT_FOUND** | Service returned 404 or explicit non-existence response | Username available for registration |

---

## 3. Executive Dossier Structure

The generated dossier must follow strict professional standards:
1. **Executive Summary**: 2-3 sentences summarizing target identity, primary confirmed channels, and risk profile.
2. **Target Identification & Telemetry Table**: Clean markdown table of confirmed handles, emails, numbers, and domains.
3. **Interactive Brand Cards Matrix**: Clickable profile links with platform SVG markers.
4. **Network & Technical Correlation**: MX, DNS, IP, and carrier data.
5. **Timeline of Activity**: Oldest to newest confirmed account creation / activity timestamps.
6. **Zero Legal Gyaan**: No generic disclaimers, no preachy advice, no lectures on cyber laws. Pure investigative evidence.

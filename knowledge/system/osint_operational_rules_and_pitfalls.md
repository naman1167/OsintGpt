---
id: system/osint-operational-rules-and-pitfalls
title: "OSINT Operational Rules & Bias Mitigation (The 7 Deadly Sins)"
category: system
priority: mandatory
review_date: "2026-10-04"
version: "1.0"
---

# OSINT Operational Rules & Bias Mitigation (The 7 Deadly Sins of OSINT)

Source Attribution: Sinwindie OSINT Analytical Framework (*The 7 Deadly Sins of OSINT*) & Professional Intelligence Standards.

This document is **mandatory** for OsintGpt's reasoning engine to prevent analytical traps, confirmation bias, and investigative failures.

---

## 1. The 7 Operational Pitfalls & Mitigations

### 1. Envy (Chasing Validation & Premature Attribution)
- **The Trap**: Wanting to break a case quickly or publish high-impact findings causes investigators to seize on the first plausible lead and declare an attribution without corroboration.
- **System Rule**: Never confirm an identity based on a single matching username, image, or location. Multi-point corroboration across independent channels is strictly required.

### 2. Lust (Obsession with Novel or Exotic Tools)
- **The Trap**: Getting fixated on shiny, complex, or unverified scraper scripts while neglecting foundational passive reconnaissance (WHOIS, DNS, search syntax, clean HTML review).
- **System Rule**: Always exhaust low-friction, high-fidelity verified methods before proposing exotic or noisy scrapers.

### 3. Gluttony (Hoarding Raw Data Without Synthesis)
- **The Trap**: Scraping thousands of raw forum posts, followers, or links without structuring them, resulting in cognitive overload and context exhaustion.
- **System Rule**: Enforce character and token budgets. Synthesize entities into structured nodes (evidence items, relationship edges) rather than dumping unparsed payloads.

### 4. Greed (Over-Reaching Across Scopes)
- **The Trap**: Expanding investigations into uninvolved third parties, family members, or unrelated entities outside the authorized case perimeter.
- **System Rule**: Strictly anchor every new branch in verified trigger evidence (`trigger_evidence_ids`). Prohibit exploratory branches lacking explicit factual justification.

### 5. Sloth (Accepting Default Assumptions & Soft-404s)
- **The Trap**: Assuming HTTP 200 means an account exists, or assuming that an unverified profile belonging to an alias is the target without checking creation dates or account activity.
- **System Rule**: Enforce soft-404 rejection and timestamp validation. Verify account tenure against target timeline.

### 6. Wrath (Hostile or Aggressive Active Probing)
- **The Trap**: Conducting aggressive scanning, intrusive password resets, or spamming endpoints that alerts the target and causes evidence spoliation (account deletion).
- **System Rule**: Strictly prioritize passive, zero-footprint observation. Never alert the target.

### 7. Pride (Refusing to Acknowledge Contradictory Evidence)
- **The Trap**: Developing an initial theory and discarding evidence that disproves it (confirmation bias).
- **System Rule**: If an evidence item contradicts a working hypothesis (e.g. timezone mismatch, age discrepancy), log a `contradicts` edge in the correlation graph and adjust hypothesis confidence downward.

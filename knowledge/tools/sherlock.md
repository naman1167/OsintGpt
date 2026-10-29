---
id: tools/sherlock
tool_id: sherlock
title: "Tool Runbook: Social Profile Discovery (Sherlock)"
category: tools
input_types: [username]
risk_level: medium
network_required: true
review_date: "2026-08-14"
version: "1.0"
---

# Social Profile Discovery (Sherlock) — Runbook

## Overview

Queries public HTTP endpoints of known social platforms for a given username.
Uses the Sherlock library's allowlisted site list.
Network destination: Public profile HTTP endpoints of listed platforms.
**No login, no scraping, no private data — only public profile existence check.**

## When to Use

- Clue type is `username`.
- Need to discover which public platforms the username exists on.
- Building a cross-platform identity correlation across public profiles.

## What It Produces

| Output Field      | Type   | Description                                     |
|-------------------|--------|-------------------------------------------------|
| found_profiles    | list   | URLs of confirmed public profiles               |
| not_found         | list   | Platforms where username does not exist         |
| error_sites       | list   | Platforms that returned errors (inconclusive)   |
| platform_count    | int    | Number of platforms checked                     |

## Key Fraud Indicators to Note

- Username found on platforms inconsistent with claimed identity.
- Profile creation dates (if visible) inconsistent with claimed history.
- Same username on both legitimate and scam-associated platforms.
- Very low platform presence for a claimed popular business.

## Chaining Guidance

- `found_profiles` URLs → pass to `local_url_heuristics` for each URL.
- Platform profile pages → extract `display_name` entities for further dork search.
- Multiple profiles with same display name → add to correlation graph.

## Limitations

- Sherlock checks HTTP status codes, not full profile content; false positives possible.
- Many platforms rate-limit or CAPTCHAize checks; `error_sites` list may be large.
- Does not check private or closed profiles.
- Username existence ≠ the account belongs to the investigated entity.

## Privacy Constraint

Only process **public usernames** shared by the investigator.
Do not correlate sherlock results with private individual residential or employment data.

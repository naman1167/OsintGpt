---
id: tools/dork-search
tool_id: dork_search
title: "Tool Runbook: Safe Dork Search"
category: tools
input_types: [username, domain, url, display_name]
risk_level: low
network_required: true
review_date: "2026-08-14"
version: "1.0"
---

# Safe Dork Search — Runbook

## Overview

Executes pre-approved, safety-validated search query templates (dorks) against configured search providers.
Templates are stored in `knowledge/dorks/`. Every template is validated by `dork_safety.py` before execution.
Network destination: Configured search provider (Google CSE, Bing, DuckDuckGo, or Manual).

## When to Use

- Clue type is `username`, `domain`, `url`, or `display_name`.
- Structured tool coverage is exhausted or incomplete.
- Looking for public web references, cached profiles, or forum mentions.
- Use as a **gap-filler**, not a primary tool.

## What It Produces

| Field          | Description                                          |
|----------------|------------------------------------------------------|
| query_used     | The rendered dork query (after placeholder fill)     |
| results        | List of search result snippets + URLs                |
| provider       | Search provider used                                 |
| result_count   | Number of results returned                           |

## Safety Gates

Every dork query must pass **all** of the following before execution:
1. Template exists in `knowledge/dorks/` with `status: approved`.
2. Template rendered with only whitelisted placeholders.
3. Blocked keyword check passes (no password/credential/dump terms).
4. Target clue is public (not a private individual's personal data).

If any gate fails, the step is skipped and logged.

## Chaining Guidance

- URLs found in results → pass to `local_url_heuristics` and optionally `urlhaus_lookup`.
- New usernames found in results → add as `username` entity to correlation graph.
- Forum/paste site results → treat as Tier 4 (LOW confidence); label as [Unverified Lead].

## Limitations

- Search index may be stale by weeks; results reflect indexed state, not live state.
- Dork results are LOW confidence (Tier 4) and must not be presented as facts.
- Google CSE and Bing rate-limit; query failures fall back to ManualProvider (human follow-up links).
- Do not chain more than 3 dork search steps per investigation to avoid search engine blocking.

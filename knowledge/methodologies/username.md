---
id: methodologies/username-investigation
title: "Investigation Methodology: Username"
category: methodologies
clue_type: username
review_date: "2026-08-14"
version: "1.0"
---

# Username Investigation Methodology

## Objective

Map a username's public presence across platforms, discover associated entities, and assess whether the account pattern is consistent with legitimate activity or fraud indicators.

## Phase 1 — Platform Discovery (Budget: 1–2 steps)

1. Run `sherlock` on the normalized username.
2. Record all confirmed public profile URLs as `public_url` entities.

## Phase 2 — Profile Surface Expansion (Budget: 1–2 steps)

3. Run `dork_search` with a username-targeted template (e.g., `"{username}" site:reddit.com OR site:twitter.com`).
4. Extract any new username aliases, display names, or URLs from results.

## Phase 3 — Cross-Platform Correlation

5. For each found platform profile URL → run `local_url_heuristics` (zero budget).
6. Add discovered `display_name` entities to the clue queue.
7. If display names differ across platforms → flag as identity inconsistency.

## Phase 4 — Entity Chaining

8. New `email` discovered → add to clue queue → run `hunter_email_verifier` + `hibp_notification` (budget permitting).
9. New `domain` discovered → add to clue queue → run `dns_domain` + `rdap`.

## Phase 5 — Synthesis

10. Run `networkx_graph` to build correlation map.
11. Compile findings: platforms found, entity links, inconsistencies.

## Fraud Signal Checklist

- [ ] Username active on scam-associated platforms (crypto pump groups, Telegram scam channels).
- [ ] Very new account age on all platforms.
- [ ] Username variations across platforms (fraud actors frequently use slight variants).
- [ ] Advertises financial services with no verifiable business registration.

## Report Guidance

Confidence cap for username findings: **MEDIUM** unless corroborated by Tier 1 source.
Do not claim the username owner's real identity.
State: "Public username `{username}` was found on {N} platforms."

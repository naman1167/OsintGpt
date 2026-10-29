---
id: methodologies/display-name-investigation
title: "Investigation Methodology: Display Name"
category: methodologies
clue_type: display_name
review_date: "2026-08-14"
version: "1.0"
---

# Display Name Investigation Methodology

## Objective

Search for public references to a display name, identify associated accounts, and assess consistency with claimed identity.

## Phase 1 — Username Derivation (Zero budget)

1. Normalise display name: remove spaces, lowercase → candidate username(s).
2. Try common patterns: `firstname_lastname`, `firstnamelastname`, `firstname.lastname`.

## Phase 2 — Platform Discovery (Budget: 1 step)

3. Run `sherlock` on the most likely username derived from display name.
4. Record found profiles.

## Phase 3 — Search Correlation (Budget: 1 step)

5. Run `dork_search` with display name template (e.g., `"{display_name}" fraud OR complaint OR scam`).
6. Run additional dork: `"{display_name}" site:linkedin.com OR site:twitter.com`.

## Phase 4 — Synthesis

7. Run `networkx_graph`.
8. Note any platform profiles, associated usernames, or domains found.

## Fraud Signal Checklist

- [ ] Display name matches known fraud reports.
- [ ] Display name associated with multiple unrelated businesses (common scam pattern).
- [ ] No verifiable public presence for a claimed prominent business figure.
- [ ] Display name slightly different from legitimate entity (impersonation).

## Report Guidance

Do not claim display name is a real person's legal name.
State: "Display name `{display_name}` appeared in {N} public references."
Confidence cap: **LOW** — display names are easily fabricated.

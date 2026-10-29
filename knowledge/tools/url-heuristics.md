---
id: tools/url-heuristics
tool_id: local_url_heuristics
title: "Tool Runbook: Local URL Heuristics"
category: tools
input_types: [url, domain]
risk_level: low
network_required: false
review_date: "2026-08-14"
version: "1.0"
---

# Local URL Heuristics — Runbook

## Overview

100% local, offline analysis of URL and domain patterns.
No network requests. No external service calls.
Detects Punycode, misleading subdomain structures, lookalike characters, typosquatting patterns.

## When to Use

- Clue type is `url` or `domain`.
- First pass before any network tool — zero cost, zero budget consumption.
- Screening URLs for obvious phishing/lookalike patterns.

## What It Produces

| Field                | Description                                           |
|----------------------|-------------------------------------------------------|
| is_punycode          | Whether the domain uses Punycode encoding             |
| homoglyph_detected   | Lookalike Unicode characters detected                 |
| subdomain_depth      | Depth of subdomain nesting                            |
| misleading_brand     | Known brand name appears in subdomain/path            |
| url_length           | Total character count                                 |
| has_ip_host          | URL uses raw IP instead of domain name               |
| suspicious_tld       | TLD on the elevated-risk list                         |
| redirect_chain       | Number of redirect hops (if followable locally)       |
| warnings             | Human-readable list of triggered heuristic rules     |

## Key Fraud Indicators to Note

- `is_punycode=True` with `homoglyph_detected=True`: Classic phishing technique.
- `misleading_brand=True`: URL impersonates a known brand.
- `has_ip_host=True`: Direct-IP URL; avoids DNS; common in malware.
- `subdomain_depth` > 4: Suspicious nesting to obscure real domain.
- Very long URL (>100 chars) with encoded parameters: May be tracking or redirect abuse.

## Chaining Guidance

- Any triggered warning → escalate to `urlhaus_lookup` and `dns_domain`.
- `misleading_brand=True` → note brand impersonation as fraud indicator.
- `has_ip_host=True` → pass IP directly to `ipquery`.

## Limitations

- Rule-based; cannot detect novel lookalike patterns not in its ruleset.
- Does not fetch the actual page content.
- Heuristics produce false positives on legitimate CDN or tracking URLs.

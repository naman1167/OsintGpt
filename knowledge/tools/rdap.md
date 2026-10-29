---
id: tools/rdap
tool_id: rdap
title: "Tool Runbook: RDAP Domain Registration"
category: tools
input_types: [domain, url]
risk_level: low
network_required: true
review_date: "2026-08-14"
version: "1.0"
---

# RDAP Domain Registration — Runbook

## Overview

Queries the authoritative IANA RDAP bootstrap to retrieve domain registration lifecycle metadata.
Uses only official registry endpoints. No credentials required.
Network destination: Official IANA RDAP bootstrap + delegated TLD registries.

## When to Use

- Clue type is `domain` or `url`.
- Need to verify when the domain was registered, who the registrar is, and registration status.
- Checking for brand-new domains used in phishing/scam patterns.

## What It Produces

| Output Field         | Type   | Description                                       |
|----------------------|--------|---------------------------------------------------|
| registration_date    | str    | ISO-8601 domain creation date                    |
| expiration_date      | str    | Domain expiry date                               |
| updated_date         | str    | Last modification date                           |
| registrar            | str    | Name of the domain registrar                     |
| status               | list   | Current registration status flags                |
| domain_age_days      | int    | Days since registration                          |

## Key Fraud Indicators to Note

- `domain_age_days` < 30: High-risk; common in phishing campaigns.
- `domain_age_days` < 7: Very high-risk; likely disposable scam domain.
- Status includes `clientHold` or `serverHold`: Domain suspended, possible abuse takedown.
- Registrar is known privacy/proxy service combined with very new domain.
- Expiry date within 30 days: May indicate abandonment.

## Chaining Guidance

- If domain < 30 days old → pair with `dns_domain` for nameserver pattern, `urlhaus_lookup` for threat check.
- If domain is on hold → note as potential takedown evidence; skip further DNS queries.
- Registrar name → can be used as a soft correlation signal across multiple domains.

## Limitations

- RDAP for some TLDs (.tk, .ml, .ga) may return limited data or fail.
- WHOIS privacy services will obscure registrant contact details — this is expected and not an error.
- Does not provide historical WHOIS data; reflects current registration state only.

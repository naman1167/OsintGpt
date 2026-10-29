---
id: tools/urlhaus
tool_id: urlhaus_lookup
title: "Tool Runbook: URLhaus Threat Index Lookup"
category: tools
input_types: [url, domain]
risk_level: low
network_required: true
review_date: "2026-08-14"
version: "1.0"
---

# URLhaus Threat Index Lookup — Runbook

## Overview

Queries the URLhaus (abuse.ch) malware URL database for threat intelligence on a URL or domain.
No API key required; uses public unauthenticated endpoint.
Network destination: urlhaus-api.abuse.ch

## When to Use

- Clue type is `url` or `domain`.
- Need to check if a URL or domain has been reported as malware, phishing, or botnet C&C.
- After DNS/RDAP shows a suspicious domain; verify against threat intel.

## What It Produces

| Output Field   | Type   | Description                                          |
|----------------|--------|------------------------------------------------------|
| query_status   | str    | `no_results` / `is_reporting_host` / `blacklisted`   |
| url_count      | int    | Number of malicious URLs reported for this host      |
| tags           | list   | Threat tags (e.g., `emoet`, `qakbot`, `phishing`)    |
| date_added     | str    | Date first reported to URLhaus                       |
| url_status     | str    | Current status of the reported URL                   |

## Key Fraud Indicators to Note

- `query_status = blacklisted`: Domain/URL actively flagged; high confidence fraud signal.
- `tags` containing `phishing`: Direct fraud indicator.
- `url_count` > 5: Persistent malicious infrastructure.
- `date_added` very recent: Active campaign.

## Chaining Guidance

- Confirmed threat hit → escalate confidence of related domain/URL clue to HIGH for fraud indicator.
- Tags can be used to correlate with known fraud campaign families.
- If `no_results`, that's a negative finding — still log it as evidence (absence of known threat record).

## Limitations

- URLhaus focuses on malware distribution; phishing coverage is secondary.
- A `no_results` result does not mean the URL is safe — it means it has not been reported.
- URLhaus data may lag active campaigns by hours to days.

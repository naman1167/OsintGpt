---
id: tools/dns-domain
tool_id: dns_domain
title: "Tool Runbook: DNS Domain Resolver"
category: tools
input_types: [domain, url]
risk_level: low
network_required: true
review_date: "2026-08-14"
version: "1.0"
---

# DNS Domain Resolver — Runbook

## Overview

Performs passive DNS resolution against standard public resolvers.
No credentials required. No data submitted to paid APIs.
Network destination: Standard DNS resolvers (system-configured or 8.8.8.8 / 1.1.1.1 fallback).

## When to Use

- Clue type is `domain` or `url` (extract domain from URL first).
- Objective is to verify domain legitimacy, hosting, or mail configuration.
- Prior to or alongside `rdap` for full domain profile.

## What It Produces

| Output Field   | Type    | Description                                    |
|----------------|---------|------------------------------------------------|
| A records      | list    | IPv4 addresses the domain resolves to          |
| AAAA records   | list    | IPv6 addresses                                 |
| MX records     | list    | Mail exchange hosts                            |
| NS records     | list    | Authoritative nameservers                      |
| TXT records    | list    | SPF, DMARC, verification tokens                |
| CNAME chain    | list    | Canonical name chain                           |

## Key Fraud Indicators to Note

- Domain resolving to known bulletproof hosting ranges.
- SPF `~all` or `-all` mismatch with claimed sending domain.
- Missing or mismatched DMARC policy.
- Very recent registration + immediate MX setup (phishing pattern).
- Wildcard A record pointing to a single IP (common in scam infrastructure).

## Chaining Guidance

- If A records return an IP → pass IP to `ipquery` for geolocation and hosting check.
- If MX host is a new domain → recurse `dns_domain` on MX host (budget permitting).
- If TXT contains suspicious tokens → log as additional evidence.
- If domain is very new → pair with `rdap` for registration date confirmation.

## Limitations

- Does not resolve behind CDNs (Cloudflare-proxied IPs will not reveal origin).
- NXDOMAIN may mean the domain was taken down; confirm with `rdap`.
- Results reflect current state only; historical DNS requires external passive-DNS services.

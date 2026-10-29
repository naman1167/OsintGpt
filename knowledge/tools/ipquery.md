---
id: tools/ipquery
tool_id: ipquery
title: "Tool Runbook: IP Geolocation and Hosting Check"
category: tools
input_types: [ip_address]
risk_level: low
network_required: true
review_date: "2026-08-14"
version: "1.0"
---

# IP Geolocation and Hosting Check — Runbook

## Overview

Queries IPQuery.io for geolocation, ASN, hosting provider, and risk signals for an IP address.
Requires `IPQUERY_API_KEY` or uses unauthenticated tier.
Network destination: api.ipquery.io

## When to Use

- A previous tool (dns_domain, rdap) produced an IP address entity.
- Clue is an IP address directly.
- Need to assess hosting infrastructure behind a suspicious domain or URL.

## What It Produces

| Output Field   | Type   | Description                                    |
|----------------|--------|------------------------------------------------|
| country        | str    | Country of IP registration                     |
| city           | str    | Approximate city                               |
| asn            | str    | Autonomous System Number                       |
| org            | str    | Network organisation / hosting provider        |
| is_vpn         | bool   | VPN service flag                               |
| is_proxy       | bool   | Proxy / anonymiser flag                        |
| is_datacenter  | bool   | Datacenter/cloud hosting flag                  |
| risk_score     | int    | IPQuery's composite risk score (0–100)         |

## Key Fraud Indicators to Note

- `is_vpn=True` or `is_proxy=True`: Concealment indicator.
- `is_datacenter=True` for a "personal" entity: Likely automated/bot infrastructure.
- `risk_score` > 60: Elevated risk; correlate with other indicators.
- Country mismatch with claimed business location.
- ASN belonging to bulletproof hosting providers.

## Chaining Guidance

- High risk score → pair finding with `urlhaus_lookup` on any URLs associated with this IP.
- Datacenter IP → note in correlation graph as infrastructure node.
- Multiple domains resolving to same IP → strong correlation signal; add to correlation graph.

## Limitations

- Geolocation accuracy is city-level; not precise to address.
- VPN/proxy detection has false negatives for novel services.
- Does not provide historical routing; reflects current BGP state.

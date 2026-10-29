---
id: methodologies/domain-investigation
title: "Investigation Methodology: Domain / Website"
category: methodologies
clue_type: domain
review_date: "2026-08-14"
version: "1.0"
---

# Domain / Website Investigation Methodology

## Objective

Profile a domain's registration, hosting, and threat intelligence to assess its legitimacy.

## Phase 1 — Local Heuristics (Zero budget)

1. Run `local_url_heuristics` on the domain.
2. Flag Punycode, misleading subdomains, homoglyphs, suspicious TLDs.

## Phase 2 — Registration Profile (Budget: 1 step)

3. Run `rdap` → registration date, registrar, status, expiration.
4. Compute `domain_age_days`. If < 30 → HIGH fraud signal.

## Phase 3 — DNS Profile (Budget: 1 step)

5. Run `dns_domain` → A, MX, NS, TXT records.
6. Extract IP addresses from A records as new entities.

## Phase 4 — IP Analysis (Budget: 1 step)

7. Run `ipquery` on the resolved IP → ASN, hosting, VPN/proxy/datacenter flags.

## Phase 5 — Threat Intelligence (Budget: 1 step)

8. Run `urlhaus_lookup` on domain → check threat tags.

## Phase 6 — Public Web References (Budget: 1 step, if budget remains)

9. Run `dork_search` with domain-targeted templates (site:, cache:, etc.).

## Phase 7 — Synthesis

10. Run `networkx_graph`.
11. Compile: age, hosting, threat hits, heuristic warnings.

## Fraud Signal Checklist

- [ ] Domain < 30 days old.
- [ ] Punycode or homoglyph mimicking a known brand.
- [ ] Hosted on bulletproof or anonymising infrastructure.
- [ ] URLhaus threat hit (especially phishing tag).
- [ ] Missing or broken SPF/DMARC for claimed sending domain.
- [ ] Registrar known for lax abuse handling.

## Report Guidance

Confidence: **HIGH** if RDAP confirms age < 7 days AND URLhaus confirms threat tag.
State clearly: "Domain `{domain}` was registered {N} days ago" — this is a Tier 1 finding.
Do not speculate on domain ownership from WHOIS alone (privacy services are standard).

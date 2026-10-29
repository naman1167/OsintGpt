---
id: methodologies/url-investigation
title: "Investigation Methodology: URL / Public Link"
category: methodologies
clue_type: url,public_url
review_date: "2026-08-14"
version: "1.0"
---

# URL / Public Link Investigation Methodology

## Objective

Assess a URL for phishing indicators, threat intelligence hits, hosting context, and content clues.

## Phase 1 — Local Heuristics (Zero budget)

1. Run `local_url_heuristics` → extract domain, check Punycode/lookalike/redirect.
2. If `has_ip_host=True` → extract IP for `ipquery`.

## Phase 2 — Threat Intelligence (Budget: 1 step)

3. Run `urlhaus_lookup` on the extracted domain.

## Phase 3 — Domain Profile (Budget: 1–2 steps)

4. Run `dns_domain` on extracted domain.
5. Run `rdap` on extracted domain.

## Phase 4 — Hosting Analysis (Budget: 1 step)

6. If IP from DNS resolved → run `ipquery` on IP.

## Phase 5 — Public Index Search (Budget: 1 step, if budget remains)

7. Run `dork_search` with URL/domain template (cache:, related:, reports).

## Phase 6 — Synthesis

8. Run `networkx_graph`.
9. Compile: heuristic warnings, threat hit, domain age, hosting profile.

## Fraud Signal Checklist

- [ ] URLhaus threat tag confirmed.
- [ ] Domain < 30 days old + custom brand in path.
- [ ] Punycode / homoglyph lookalike of known brand.
- [ ] Hosted on datacenter with VPN/proxy flags.
- [ ] URL found in scam reports or consumer warning forums.

## Report Guidance

Confidence: **HIGH** if URLhaus hit + domain age < 7 days corroborated (Tier 1 + Tier 2).
State: "URL `{masked_url}` was flagged by URLhaus with tags: {tags}."
Do not make content claims about URLs that were not actually fetched.

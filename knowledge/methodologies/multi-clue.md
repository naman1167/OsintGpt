---
id: methodologies/multi-clue-investigation
title: "Investigation Methodology: Multi-Clue and Mixed Input"
category: methodologies
clue_type: multi
review_date: "2026-08-14"
version: "1.0"
---

# Multi-Clue and Mixed Input Investigation Methodology

## Objective

Coordinate parallel investigation of multiple clue types, maximise correlation across extracted entities, and synthesise a unified fraud assessment.

## Phase 1 — Clue Inventory and Priority Ranking

1. List all extracted clues by type.
2. Prioritise by confidence of clue extraction: `high` → `medium` → `low`.
3. Group by tool affinity (clues sharing tools get batched).
4. Reserve budget proportionally: do not spend all budget on the first clue.

## Phase 2 — Local-First Pass (Zero budget)

4. Run all applicable local/offline tools first across all clues:
   - `phone_phonenumbers`, `libphonenumber` for any phone clues.
   - `local_url_heuristics` for any URL/domain clues.
   - `bitcoin_format`, `ethereum_format` for any crypto clues.
   - `image_context` for any image clues.

## Phase 3 — Network Tool Dispatch (Budget: split by clue count)

5. For each primary clue type, follow the relevant methodology (username.md, email.md, domain.md, etc.).
6. Allocate no more than ⌊budget / clue_count⌋ steps per clue type initially.
7. Reserve 1–2 steps for discovered entities.

## Phase 4 — Cross-Clue Correlation

8. After primary tool runs, correlate findings:
   - Same IP across multiple domains → shared infrastructure cluster.
   - Username matching email local-part → strong identity signal.
   - Phone country code matching domain hosting country → consistency check.
   - Crypto address output matching known exchange → off-ramp confirmation.

## Phase 5 — Synthesis

9. Run `networkx_graph` → builds unified correlation map.
10. Rank findings by confidence; suppress NONE-confidence claims.

## Report Guidance

For multi-clue investigations, structure the report with one section per clue type.
Add a "Cross-Clue Correlations" section after individual analyses.
Highlight the strongest cluster of evidence linking multiple indicators.

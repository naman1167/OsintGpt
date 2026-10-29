---
id: system/evidence-policy
title: "Evidence Collection and Validation Policy"
category: system
priority: mandatory
review_date: "2026-08-14"
version: "1.0"
---

# Evidence Collection and Validation Policy

## Principle of Source Traceability

Every piece of information ingested as evidence must have:

1. **Source Tool ID** — The registered adapter name that produced it.
2. **Evidence ID** — A UUID assigned at ingestion time by the evidence ingest module.
3. **Raw Output Reference** — The original tool output (preserved in the evidence store).
4. **Retrieval Timestamp** — UTC ISO-8601 timestamp.
5. **Confidence Ceiling** — Bounded by the source tool's declared reliability tier.

Claims without evidence IDs are **inadmissible** in the final report.

## Evidence Tiers

| Tier | Sources                                          | Max Confidence |
|------|--------------------------------------------------|----------------|
| 1    | Official IANA RDAP, DNS, Public ledger           | HIGH           |
| 2    | Platform HTTP endpoint (e.g., Sherlock)          | MEDIUM         |
| 3    | Third-party API (IPQuery, Hunter, HIBP)          | MEDIUM         |
| 4    | Search engine index (dork search results)        | LOW            |
| 5    | Heuristic / local inference                      | LOW            |

## Evidence Validity Rules

- Evidence expires after **30 days** unless refreshed.
- Conflicting evidence must be flagged — do not silently prefer one side.
- Evidence from blocked/quarantined sources must be marked `UNTRUSTED`.
- No synthetic evidence (AI-generated data without a real tool call) is admissible.

## Correlation Requirements

Before linking two entities, the confidence engine must see:
- At minimum **2 independent evidence items** from **different tiers**.
- No circular correlation (A→B→A does not strengthen A→B).

## Final Report Admissibility

The final report may only cite:
- Evidence with status `VERIFIED` or `PROBABLE`.
- Correlation links with strength ≥ 0.4.
- Claims supported by at least one Tier 1–3 source.

Speculative leads (Tier 4–5 only) must be clearly labelled as **"Unverified Lead"** and not presented as facts.

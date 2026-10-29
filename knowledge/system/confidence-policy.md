---
id: system/confidence-policy
title: "Confidence Scoring Policy"
category: system
priority: mandatory
review_date: "2026-08-14"
version: "1.0"
---

# Confidence Scoring Policy

## Confidence Levels

| Level  | Numeric Range | Meaning                                                       |
|--------|---------------|---------------------------------------------------------------|
| HIGH   | 0.75 – 1.00   | Multiple independent Tier 1–2 sources confirm the finding     |
| MEDIUM | 0.40 – 0.74   | Single Tier 1–2 source or corroborating Tier 3 sources       |
| LOW    | 0.10 – 0.39   | Only heuristic, dork-result, or single third-party source    |
| NONE   | 0.00 – 0.09   | No supporting evidence; do not publish this claim            |

## Scoring Rules

1. **Source ceiling**: A finding's confidence cannot exceed its weakest supporting source tier.
2. **Corroboration bonus**: Each additional independent source at the same tier adds +0.10, capped at tier ceiling.
3. **Contradiction penalty**: A contradicting Tier 1–2 source reduces confidence by 0.20.
4. **Age penalty**: Evidence older than 30 days reduces confidence by 0.10 per additional 30-day period.
5. **Speculation prohibition**: AI inference without evidence counts as NONE.

## Report Presentation Rules

- Claims with confidence NONE must be omitted from the final report.
- Claims with confidence LOW must carry the label **[Unverified Lead]**.
- Claims with confidence MEDIUM carry no special label.
- Claims with confidence HIGH carry the label **[Corroborated Finding]**.

## Confidence Engine Authority

The `app/core/confidence_engine.py` module is the **authoritative scorer**.
This Markdown file is guidance only; the engine's computed score always takes precedence.
Never override or suppress the engine's output in a prompt.

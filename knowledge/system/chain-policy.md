---
id: system/chain-policy
title: "Investigation Chain and Budget Policy"
category: system
priority: mandatory
review_date: "2026-08-14"
version: "1.0"
---

# Investigation Chain and Budget Policy

## Query Budget

Every investigation session operates under a **hard query budget**:

- Default max external requests: **10 per run** (configurable via `MAX_EXTERNAL_REQUESTS_PER_RUN`).
- Local (offline) tools do not consume budget.
- Budget is enforced by the live agent, not by this document.

## Chain Construction Rules

1. **Only registered tools may be chained.** Tools not in `OSINT_ADAPTERS` registry are forbidden.
2. **One plan per session.** The user approves the plan once. Do not re-plan mid-execution without user consent.
3. **Stop on budget exhaustion.** Do not exceed the approved budget even if more steps seem useful.
4. **Stop on policy block.** If a planned step would violate safety or privacy policy, skip it and log the reason.
5. **Discovered entities may spawn new steps** but must not exceed the remaining budget.
6. **No speculative chains.** Do not plan tool steps for entities that have not yet been observed in evidence.

## Step Ordering Guidance

For best evidence quality, prefer this execution order:

1. Local/offline tools first (format validation, heuristics, EXIF, hash).
2. Free public APIs (DNS, RDAP, Blockstream, URLhaus) — consume budget but no paid key.
3. Paid APIs (Hunter, HIBP, IPQuery, phone validators) — consume budget + API key.
4. Search/dork tools last, to fill gaps not covered by structured APIs.

## Chain Termination Conditions

Stop the chain and move to report generation when:
- Budget is exhausted.
- All planned steps are complete.
- `stop_requested` flag is set by user.
- Three consecutive steps produce no new evidence.
- A step raises a safety/policy exception.

## New Clue Chain Depth Limit

Discovered entities from tool outputs may trigger at most **2 additional chain steps** beyond the approved plan.
This prevents runaway recursive investigation.

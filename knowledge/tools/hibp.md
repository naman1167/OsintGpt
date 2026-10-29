---
id: tools/hibp
tool_id: hibp_notification
title: "Tool Runbook: HIBP Breach Notification"
category: tools
input_types: [email]
risk_level: medium
network_required: true
review_date: "2026-08-14"
version: "1.0"
---

# Have I Been Pwned (HIBP) Breach Notification — Runbook

## Overview

Queries the HaveIBeenPwned API v3 for public breach notification metadata associated with an email.
Returns breach metadata only — **zero passwords, zero raw PII from breach dumps**.
Requires `HIBP_API_KEY`.
Network destination: haveibeenpwned.com/api/v3/

## When to Use

- Clue type is `email`.
- Need to understand if the email has appeared in known public breach notifications.
- Building a risk profile of an entity's digital security posture.

## What It Produces

| Output Field   | Type   | Description                                          |
|----------------|--------|------------------------------------------------------|
| breach_count   | int    | Number of distinct breaches the email appears in    |
| breaches       | list   | Names, dates, and data-class categories of breaches |
| paste_count    | int    | Number of paste sites the email appeared in         |

## Data Class Guidance

Breaches include a `data_classes` list. Key classes to note for fraud:
- `Passwords`: Account compromise risk.
- `Phone numbers`: Cross-referencing risk.
- `IP addresses`: Activity correlation.
- `Financial data`: Direct fraud risk indicator.

## Critical Privacy Rule

**Never output raw password hashes, leaked passwords, or full breach dump contents.**
HIBP returns only metadata (breach names, dates, data class categories).
That is the only data that may appear in the report.

## Chaining Guidance

- High breach count → elevate digital risk score.
- Presence of `Financial data` class → note as elevated fraud risk.
- Cross-reference breach dates with clue entity's claimed activity timeline.

## Limitations

- HIBP only covers publicly disclosed breaches; private/undisclosed breaches not included.
- Presence in a breach does not mean account was actively compromised.
- Email may appear due to third-party data sharing, not direct compromise.

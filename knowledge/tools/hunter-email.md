---
id: tools/hunter-email
tool_id: hunter_email_verifier
title: "Tool Runbook: Hunter Email Verifier"
category: tools
input_types: [email]
risk_level: medium
network_required: true
review_date: "2026-08-14"
version: "1.0"
---

# Hunter Email Verifier — Runbook

## Overview

Verifies email address deliverability and metadata via Hunter.io API.
Requires `HUNTER_API_KEY`. Consumes paid API quota.
Network destination: api.hunter.io

## When to Use

- Clue type is `email`.
- Need to verify whether the email is deliverable, disposable, or freemail.
- Checking if the email domain matches a known legitimate corporate domain.

## What It Produces

| Output Field    | Type   | Description                                        |
|-----------------|--------|----------------------------------------------------|
| status          | str    | valid / invalid / unknown / accept_all             |
| score           | int    | Hunter confidence score (0–100)                    |
| disposable      | bool   | Disposable email service flag                      |
| freemail        | bool   | Free email provider (Gmail, Yahoo, etc.)           |
| mx_records      | bool   | Whether domain has valid MX records                |
| smtp_check      | bool   | Whether SMTP verification passed                   |

## Key Fraud Indicators to Note

- `disposable=True`: Strong fraud signal; temporary email.
- `status=invalid` + claimant says it's their contact: Mismatch.
- `score < 40`: Low confidence deliverability.
- Domain is freemail for a claimed business entity.

## Privacy Constraint

**Only submit email addresses provided directly by the investigator as a clue.**
Do not reconstruct or guess email addresses from names. Do not submit emails of private individuals unless they are provided as explicit fraud clues.

## Chaining Guidance

- If `mx_records=True` → extract domain and pass to `dns_domain` + `rdap`.
- If `disposable=True` → cross-reference domain with `urlhaus_lookup`.

## Limitations

- Hunter score is probabilistic; a high score does not guarantee a real account.
- SMTP check may be blocked by some mail servers.
- `accept_all` status means the server accepts all addresses; deliverability unverifiable.

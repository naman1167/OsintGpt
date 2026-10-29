---
id: system/privacy-policy
title: "Privacy Protection Policy"
category: system
priority: mandatory
review_date: "2026-08-14"
version: "1.0"
---

# Privacy Protection Policy

## Scope

This policy applies to all information processed during any OsintGpt investigation session, regardless of who initiated the investigation.

## Minimum Necessary Principle

Only the data **strictly necessary** for the investigation objective may be collected, processed, or retained.
Do not collect additional data about adjacent people, family members, or associates beyond what is directly relevant to the fraud indicator.

## Private vs. Public Person Distinction

| Subject Type    | Permitted Analysis                          | Forbidden Analysis                        |
|-----------------|---------------------------------------------|-------------------------------------------|
| Public entity   | Any public-record tool                      | Private contact data, family members      |
| Business entity | Registration, DNS, threat intel             | Employee personal data                    |
| Private person  | Public profile URL, username correlation    | Address, family, employment, health, age  |

## Data Minimization in Output

- Mask phone numbers in reports: show only country code + last 4 digits.
- Mask email local-parts in reports: `u***@domain.com` format.
- Never output full national IDs, passport numbers, or SSN-equivalents even if found in a public source.
- Never output full crypto wallet private keys.

## Retention Limits

- Raw tool outputs are retained for the duration of the session + 24 hours for report generation.
- After report delivery, raw outputs must be deletable on user request.
- PII fields in evidence store must be encryptable at rest.

## Third-Party Tool Data Sharing

When using external tools (Hunter, HIBP, IPQuery, Veriphone, etc.):
- Only the specific clue value is sent to the API (no additional context).
- The API's privacy policy must be referenced in the evidence record.
- No bulk queries that reveal investigation scope to external services.

## Children's Data

Any data that may relate to a minor (under 18) must be rejected immediately.
Do not attempt to verify or correlate any clue that involves a named minor.

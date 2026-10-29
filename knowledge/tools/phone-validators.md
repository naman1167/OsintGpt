---
id: tools/phone-validators
tool_id: phone_phonenumbers,phoneinfoga,libphonenumber,abstract_phone,numverify,numlookup,veriphone
title: "Tool Runbook: Phone Number Validation Stack"
category: tools
input_types: [phone]
risk_level: low
network_required: false
review_date: "2026-08-14"
version: "1.1"
---

# Phone Number Validation Stack — Runbook

## Overview

FraudTrace uses a layered phone validation stack. Lower-risk local tools run first, external CLI tools or APIs only when necessary or confirmed.

### Stack Order

1. **phone_phonenumbers** — Local, offline. Google libphonenumber via Python. No network.
2. **phoneinfoga** — Local Go CLI tool. Numbering metadata, carrier allocations, and public search mentions.
3. **libphonenumber** — Local, offline. Format + numbering plan + timezone.
4. **abstract_phone** — External API. Requires `ABSTRACT_PHONE_API_KEY`. Line type, carrier.
5. **numverify** — External API. Requires `NUMVERIFY_API_KEY`. HLR-lite validation.
6. **numlookup** — External API. Requires `NUMLOOKUP_API_KEY`. Number type + location.
7. **veriphone** — External API. Requires `VERIPHONE_API_KEY`. Format + carrier metadata.

## When to Use

- Clue type is `phone`.
- Always start with local adapters (1–2). Only escalate to external (3–6) if format validation fails or carrier data is needed.

## What the Stack Produces

| Field          | Source            | Description                                    |
|----------------|-------------------|------------------------------------------------|
| E164 format    | libphonenumber    | Canonical normalized phone number              |
| country_code   | libphonenumber    | ISO country code                               |
| line_type      | abstract_phone    | mobile / landline / voip / unknown             |
| carrier        | abstract_phone    | Operator name                                  |
| valid          | numverify         | HLR active-status flag                         |
| location       | numlookup         | Region/city of registration                    |
| timezone       | libphonenumber    | Phone number timezone(s)                       |

## Key Fraud Indicators to Note

- `line_type=voip`: Virtual number; common in scam operations.
- Country code mismatch with claimed business location.
- Invalid format (fails E.164 parsing): Likely fake.
- VoIP number presenting as a business landline.

## Privacy Constraint

**Format and line-type validation only.** 
Do not attempt subscriber identity lookup or residential address correlation from phone numbers.
Do not output the full phone number in the report — mask as `+{country_code}XXXXXX{last4}`.

## Chaining Guidance

- VoIP confirmed → note as high fraud signal; cross-reference with dork_search.
- Country mismatch → note inconsistency; do not make identity claims.

## Limitations

- HLR queries (active subscriber check) are not performed to avoid telecom privacy violations.
- VOIP detection accuracy varies by provider; newer VoIP numbers may appear as mobile.

---
id: methodologies/phone-investigation
title: "Investigation Methodology: Phone Number"
category: methodologies
clue_type: phone
review_date: "2026-08-14"
version: "1.0"
---

# Phone Number Investigation Methodology

## Objective

Validate format, determine line type, identify carrier, and flag VoIP or inconsistencies.

## Phase 1 — Format Validation (Zero budget)

1. Run `phone_phonenumbers` → E.164 normalisation, country code, line type hint, timezones.
2. Run `libphonenumber` → numbering plan, region, carrier (offline data).
3. If format invalid → stop chain; report "Phone number failed format validation."

## Phase 2 — Carrier Validation (Budget: 1–2 steps)

4. If `ABSTRACT_PHONE_API_KEY` configured → run `abstract_phone` → live line type + carrier.
5. Alternatively: `numverify`, `numlookup`, or `veriphone` (whichever is configured).

## Phase 3 — Search Correlation (Budget: 1 step, if budget remains)

6. Run `dork_search` with phone-targeted template (only if VoIP or anomalies detected).

## Phase 4 — Synthesis

7. Compile: E.164, country, line type, carrier, any VoIP flags.

## Fraud Signal Checklist

- [ ] VoIP number type confirmed.
- [ ] Country code inconsistent with claimed business location.
- [ ] Failed E.164 format validation (fake or truncated number).
- [ ] Known disposable VoIP provider (Google Voice, TextNow, Burner patterns).

## Privacy and Report Guidance

**Never attempt subscriber identity lookup.**
Mask in report: Show only `+{country_code}XXXXXX{last4}`.
State: "Phone number format validates as a {line_type} number registered in {country}."
Do not claim the number belongs to a specific person.

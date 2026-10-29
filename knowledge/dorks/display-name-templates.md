---
id: dorks/display-name-templates
title: "Safe Dork Templates: Display Name / Entity Name Search"
category: dorks
status: approved
clue_type: display_name
review_date: "2026-08-14"
version: "1.0"
---

# Safe Dork Templates: Display Name / Entity Name Search

## Safety Rules for Display Name Dorks

- Only use for public entities or business/organisation names.
- Do not use for private individual names combined with any PII.
- Placeholder `{display_name}` must be quoted in the query.
- Max results to ingest: 10 per query.

## Approved Templates

### TPL-N-001: Entity Name Fraud Search
```
"{display_name}" fraud OR scam OR complaint OR fake
```
**Use when**: Checking if the entity name is associated with reported fraud.
**Confidence yield**: LOW-MEDIUM

### TPL-N-002: Entity Name on Social Platforms
```
"{display_name}" site:linkedin.com OR site:twitter.com OR site:facebook.com
```
**Use when**: Finding public social media presence for a claimed entity.
**Confidence yield**: LOW

### TPL-N-003: Entity Name and Financial Fraud
```
"{display_name}" "investment" OR "crypto" OR "return" OR "profit" complaint
```
**Use when**: Suspected investment scam investigation.
**Confidence yield**: LOW-MEDIUM

### TPL-N-004: Entity on News/Media
```
"{display_name}" site:reuters.com OR site:bbc.com OR site:ndtv.com
```
**Use when**: Checking if the entity has been mentioned in credible media.
**Confidence yield**: LOW (presence in media is not verification)

### TPL-N-005: Business Registration Search (India)
```
"{display_name}" site:mca.gov.in OR site:companieshouse.gov.uk
```
**Use when**: Checking if a claimed Indian or UK company name is officially registered.
**Confidence yield**: MEDIUM (official government directory)

## Placeholder Validation

`{display_name}` must:
- Be the name as provided; no PII appended
- Be quoted in the rendered query to avoid word splitting
- Not contain: DOB, address, national ID, phone number

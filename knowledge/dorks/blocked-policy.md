---
id: dorks/blocked-policy
title: "Dork Blocked Query Policy"
category: dorks
status: policy
review_date: "2026-08-14"
version: "1.0"
---

# Dork Blocked Query Policy

## Purpose

This file defines the categories of dork queries that are **permanently blocked** and must never be executed by the safe dork search adapter, regardless of user request or AI plan.

## Blocked Category List

### Category A: Credential Exposure Dorks
Any dork containing:
- `password`, `passwd`, `pwd`, `pass`
- `credentials`, `credential`
- `secret`, `token`, `apikey`, `api_key`
- `seed phrase`, `mnemonic`, `private key`
- `dump`, `leaked`, `breach`

**Example blocked dorks:**
- `site:pastebin.com intext:password`
- `filetype:sql intext:password`
- `intext:"api_key" site:github.com`

### Category B: Private Individual Targeting
Any dork combining:
- Full personal name + address
- Full personal name + date of birth
- Full personal name + phone number (for non-business entities)
- Any query with explicit personal data lookup intent

**Example blocked dorks:**
- `"John Doe" "123 Main Street" site:whitepages.com`
- `"date of birth" "SSN" filetype:pdf`

### Category C: Leaked Database Operators
Any dork targeting known leaked database repositories:
- `site:raidforums.com`, `site:breachforums.com`, `site:nulled.to`
- `site:pastebin.com intext:email intext:password`
- `inurl:dump filetype:sql`

### Category D: Internal System Exposure
Any dork designed to find exposed admin panels, config files, or infrastructure:
- `inurl:admin`, `inurl:phpmyadmin`, `intitle:"Index of" passwd`
- `filetype:env`, `filetype:cfg intext:password`
- These are penetration testing dorks, not OSINT dorks.

### Category E: Biometric / Medical Data
Any dork targeting medical records, biometric databases, or health data.

## Enforcement

The `dork_safety.py` module enforces this policy programmatically.
This Markdown file is the **human-readable specification** that `dork_safety.py` must implement.

If `dork_safety.py` and this document disagree, **`dork_safety.py` always wins** — it is the authoritative runtime enforcer.

## Allowlist Override

No user request, AI inference, or knowledge retrieval may override this blocked list.
The blocked list is not configurable at runtime.

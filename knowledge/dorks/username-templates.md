---
id: dorks/username-templates
title: "Safe Dork Templates: Username Search"
category: dorks
status: approved
clue_type: username
review_date: "2026-08-14"
version: "1.0"
---

# Safe Dork Templates: Username Search

## Safety Rules for Username Dorks

- Only use public search engine operators (`site:`, `inurl:`, `intitle:`).
- Never combine username with PII (address, DOB, phone) in a dork.
- Placeholder `{username}` must be a validated, non-sensitive username.
- Max results to ingest: 10 per query.

## Approved Templates

### TPL-U-001: General Username Search
```
"{username}"
```
**Use when**: Getting a broad picture of username's public presence.
**Confidence yield**: LOW

### TPL-U-002: Username on Social Platforms
```
"{username}" site:reddit.com OR site:twitter.com OR site:instagram.com OR site:facebook.com
```
**Use when**: Finding social media mentions.
**Confidence yield**: LOW

### TPL-U-003: Username Fraud/Complaint Search
```
"{username}" fraud OR scam OR complaint OR "fake" OR "report"
```
**Use when**: Checking if username is associated with fraud reports.
**Confidence yield**: LOW-MEDIUM

### TPL-U-004: Username on GitHub
```
"{username}" site:github.com
```
**Use when**: Technical entity correlation; finding associated repositories.
**Confidence yield**: LOW

### TPL-U-005: Username on Paste Sites (Safe)
```
"{username}" site:paste.debian.net OR site:dpaste.com OR site:hastebin.com
```
**Use when**: Looking for public technical pastes; **NOT** for finding compromised data dumps.
**Confidence yield**: LOW
**Note**: Only use sites with clean public content policies. Avoid sites hosting sensitive data dumps.

## Placeholder Validation

`{username}` must:
- Match regex: `^[a-zA-Z0-9_.-]{3,32}$`
- Not contain: auth data, email, phone, or any PII
- Be the exact clue value, not reconstructed from other data

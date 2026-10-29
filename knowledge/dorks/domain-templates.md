---
id: dorks/domain-templates
title: "Safe Dork Templates: Domain / URL Search"
category: dorks
status: approved
clue_type: domain,url
review_date: "2026-08-14"
version: "1.0"
---

# Safe Dork Templates: Domain / URL Search

## Safety Rules for Domain Dorks

- Only use public search engine operators.
- Placeholder `{domain}` must be a validated domain (not a raw IP).
- Never combine domain with credential-harvesting operators.
- Max results to ingest: 10 per query.

## Approved Templates

### TPL-D-001: General Domain References
```
site:{domain}
```
**Use when**: Getting an overview of what the search engine has indexed for this domain.
**Confidence yield**: LOW

### TPL-D-002: Domain Fraud/Scam Reports
```
"{domain}" fraud OR scam OR phishing OR "reported" OR "fake"
```
**Use when**: Checking if domain appears in consumer fraud reports.
**Confidence yield**: LOW-MEDIUM

### TPL-D-003: Domain on Complaint Forums
```
"{domain}" site:complaintsboard.com OR site:trustpilot.com OR site:bbb.org
```
**Use when**: Finding business complaints and consumer reviews.
**Confidence yield**: LOW-MEDIUM

### TPL-D-004: Subdomain Discovery (Safe)
```
site:{domain} -www
```
**Use when**: Discovering indexed subdomains for infrastructure mapping.
**Confidence yield**: LOW

### TPL-D-005: Domain in Archive
```
"{domain}" site:web.archive.org
```
**Use when**: Checking if domain has been archived (indicates it was once active).
**Confidence yield**: LOW

### TPL-D-006: Related Domains
```
related:{domain}
```
**Use when**: Finding thematically similar domains (may reveal campaign clusters).
**Confidence yield**: LOW

### TPL-D-007: URL in Scam Reports
```
"{url}" OR "{domain}" site:scamadviser.com OR site:scamdoc.com
```
**Use when**: Checking third-party scam assessment services.
**Confidence yield**: LOW

## Placeholder Validation

`{domain}` must:
- Match regex: `^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$`
- Not be a raw IP address
- Not contain auth material or sensitive data in path components

`{url}` must:
- Be a valid HTTP/HTTPS URL
- Not contain authentication tokens, session IDs, or API keys in query string

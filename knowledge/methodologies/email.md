---
id: methodologies/email-investigation
title: "Investigation Methodology: Email Address"
category: methodologies
clue_type: email
review_date: "2026-08-14"
version: "1.0"
---

# Email Address Investigation Methodology

## Objective

Validate deliverability, assess breach exposure, and characterise the email domain to detect fraud indicators.

## Phase 1 — Format Validation (Zero budget)

1. Validate email format locally (regex + RFC 5322 check).
2. Extract domain portion (e.g., `@domain.com` → `domain`).
3. Check for known disposable email service domains (local list).

## Phase 2 — Domain Analysis (Budget: 2 steps)

4. Run `dns_domain` on the email domain → verify MX records exist.
5. Run `rdap` on the email domain → check registration age.

## Phase 3 — Email Verification (Budget: 1 step)

6. Run `hunter_email_verifier` → deliverability, disposable flag, freemail flag.

## Phase 4 — Breach Exposure (Budget: 1 step)

7. Run `hibp_notification` → breach count and data class categories.

## Phase 5 — Search Correlation (Budget: 1 step, if budget remains)

8. Run `dork_search` with email-targeted template (e.g., `"{email}" fraud OR scam`).

## Phase 6 — Synthesis

9. Run `networkx_graph`.
10. Link email → domain → IP → platform presence.

## Fraud Signal Checklist

- [ ] Disposable email service (Mailinator, Guerrilla Mail, 10-minute-mail variants).
- [ ] Email domain registered very recently (< 30 days).
- [ ] High breach exposure combined with financial data class.
- [ ] Free email used for claimed business correspondence.
- [ ] SMTP check fails (email may not exist).

## Report Guidance

Mask email as `u***@domain.com` in report.
State breach count: "This email has appeared in {N} publicly disclosed breach notifications."
Do not list specific breach data classes beyond what's needed.
Confidence cap: **MEDIUM** for email findings; **HIGH** only if Tier 1 DNS+RDAP both confirm domain anomalies.

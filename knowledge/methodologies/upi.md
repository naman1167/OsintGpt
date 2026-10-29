---
id: methodologies/upi-investigation
title: "Investigation Methodology: UPI / VPA"
category: methodologies
clue_type: upi
review_date: "2026-08-14"
version: "1.0"
---

# UPI / VPA Investigation Methodology

## Objective

Validate UPI VPA format, identify the PSP handle, analyse the domain portion, and assess consistency with claimed identity.

## Phase 1 — Format Validation (Zero budget)

1. Validate UPI VPA format: `localpart@pspsuffix` structure.
2. Extract PSP handle (the part after `@`): e.g., `@okicici`, `@paytm`, `@ybl`, `@upi`.
3. Cross-reference PSP handle against known NPCI-registered PSP list (in `knowledge/sources/upi-psp-list.md`).

## Phase 2 — PSP Domain Analysis (Budget: 1 step)

4. Run `dns_domain` on the PSP domain.
5. Run `rdap` on the PSP domain to confirm it's a legitimate registered bank/PSP domain.

## Phase 3 — Username Correlation (Budget: 1 step)

6. Extract username portion of the VPA (before `@`).
7. If username matches the `username` clue type → run `sherlock` on it.

## Phase 4 — Search Correlation (Budget: 1 step, if budget remains)

8. Run `dork_search` with VPA-targeted template (e.g., `"{vpa}" fraud OR scam OR complaint`).

## Fraud Signal Checklist

- [ ] PSP handle not in NPCI-registered list (fake PSP domain).
- [ ] VPA username matches known fraud report names.
- [ ] PSP domain registered recently (possible fake UPI endpoint).
- [ ] Multiple VPAs with same username but different PSPs in the same case.

## Report Guidance

**No bank account or subscriber lookup.**
State: "UPI VPA `{masked_vpa}` uses PSP handle `@{psp}` which is {registered/not found in} NPCI-registered PSP list."
Mask VPA as `{first3}***@{psp}` in report.
Confidence cap: **MEDIUM** for format analysis; **HIGH** only if PSP is confirmed fake via RDAP.

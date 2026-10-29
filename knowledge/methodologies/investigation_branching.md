---
id: methodologies/investigation-branching
title: "Investigation Branching & Adaptive Methodology Playbook"
category: methodologies
clue_type: "username,email,phone,domain,url,crypto_address,image"
review_date: "2026-10-04"
version: "1.0"
---

# Investigation Branching & Adaptive Methodology Playbook

This document defines operational rules for adaptive investigation branching across clue types in FraudTrace.

---

## 1. General Branching Principles

1. **Evidence Grounding Requirement**: Every proposed branch MUST reference one or more verified, public evidence items (`trigger_evidence_ids`) already existing in the current case.
2. **No Arbitrary Execution**: The LLM planner proposes branches; a deterministic backend validator validates them; the existing orchestrator executes approved branches.
3. **No Automatic Identity Claims**: Branching across identical usernames, domains, or hashes creates `possible_association` correlations ONLY. It MUST NEVER create `same_person`, `confirmed_identity`, or `same_owner` claims.
4. **Diminishing Returns & Stopping Conditions**: Branching automatically pauses if consecutive tool executions yield no new entities or evidence.

---

## 2. Clue Type Branching Rules

### 2.1 Username
- **Permitted Branch Actions**:
  - `sherlock`: Public social media profile discovery across supported public platforms.
  - `dork_search`: Site-restricted search engine queries (`site:github.com "username"`).
- **Prohibitions**:
  - Never conclude account ownership or identity match from username alone.
  - Never attempt login automation, password resets, or scraping private profiles.

### 2.2 Email Address
- **Permitted Branch Actions**:
  - `hunter_email_verifier`: Format validation and domain deliverability status.
  - `hibp_notification`: Public breach notification index check (exposure counts only).
  - `dns_domain`: Domain pivot on the email domain portion.
- **Prohibitions**:
  - Never retrieve passwords, auth tokens, session cookies, or plaintext credentials.
  - Never infer real-world subscriber identity from email address alone.

### 2.3 Phone Number
- **Permitted Branch Actions**:
  - `phone_phonenumbers` / `libphonenumber`: Offline E.164 parsing, country code, timezones, and line type classification.
  - `abstract_phone` / `numverify` / `veriphone`: Authorized cloud numbering plan lookup.
- **Prohibitions**:
  - Never infer subscriber identity or home address from carrier or numbering metadata alone.

### 2.4 Domain Name
- **Permitted Branch Actions**:
  - `dns_domain`: Passive DNS records (A, AAAA, MX, NS, TXT, SPF/DMARC).
  - `rdap`: Authoritative WHOIS/RDAP lifecycle and registrar info.
  - `local_url_heuristics`: Punycode and typosquatting risk evaluation.
  - `urlhaus_lookup`: Public malware/phishing threat index check.
- **Prohibitions**:
  - Never infer domain ownership or person identity from hosting server IPs or registrar metadata alone.

### 2.5 URL
- **Permitted Branch Actions**:
  - `local_url_heuristics`: Structure analysis and query parameter normalization.
  - `dns_domain`: Domain pivot on URL's target domain.
  - `urlhaus_lookup`: URL reputation check.
- **Prohibitions**:
  - Must strictly respect SSRF controls (reject private IPs, RFC 1918, loopbacks, link-locals, internal domains).
  - Never follow redirects beyond `MAX_REDIRECT_HOPS`.

### 2.6 Image
- **Permitted Branch Actions**:
  - `exiftool`: Public camera/GPS EXIF metadata extraction.
  - `tesseract`: Optical Character Recognition (OCR) to extract text/usernames/urls.
  - `imagehash`: Perceptual hashing (pHash/dHash) for duplicate image detection.
  - `reverse_image_launcher`: Manual Google/Yandex/TinEye search links.
- **Prohibitions**:
  - Never treat face detection or facial similarity metrics as proof of identity.

### 2.7 Cryptocurrency Address (Bitcoin / EVM)
- **Permitted Branch Actions**:
  - `bitcoin_format` / `ethereum_format`: Local address format validation and checksum verification.
  - `blockstream_esplora`: Public read-only blockchain transaction summary lookup.
- **Prohibitions**:
  - Never infer wallet owner identity from blockchain ledger transactions.

---

## 3. Branch Lifecycle & Validation Pipeline

```
Evidence → Entity Extraction → Branch Planner (LLM) → Branch Validator (Code) → Approved Branch → Execution
```
- **Validation Checks**:
  1. Trigger Evidence Existence & Case Ownership
  2. Input Entity Verification in Evidence
  3. Tool Capability & Registration Check
  4. SSRF & Sensitive Policy Enforcement
  5. Cycle & Duplicate Prevention (`entity_value` + `action` history)
  6. Depth Limit (`MAX_INVESTIGATION_DEPTH`) & Query Budget Enforcement

# Dork Knowledge Base & Safe Query Chaining

## Overview

The Dork Knowledge Base provides **OsintGpt** with a secure, curated collection of public-search OSINT dork templates. The AI orchestrator uses this knowledge layer internally to identify relevant search patterns for natural-language clues (e.g., usernames, domains, URLs, display names), render placeholders securely, and execute bounded searches without search-engine scraping.

---

## 1. Catalogued Knowledge Sources

| Source Repository / Reference | Source Type | Review Status | Notes |
|---|---|---|---|
| [`cipher387/Dorks-collections-list`](https://github.com/cipher387/Dorks-collections-list) | Primary Directory (`github_repo`) | Verified | Ingested with commit tracking and content hashing. Depth $\le 1$. |
| [`Just-Roma/DorkingDB`](https://github.com/Just-Roma/DorkingDB) | Dork Collection (`github_repo`) | Catalogue Only | Reference list only; sensitive categories blocked. |
| [`BullsEye0/google_dork_list`](https://github.com/BullsEye0/google_dork_list) | Dork Collection (`github_repo`) | Catalogue Only | Reference only; exploit dorks filtered out. |
| [`zeinebHajRomdhane/awesome-google-dorks`](https://github.com/zeinebHajRomdhane/awesome-google-dorks) | Curated List (`github_repo`) | Catalogue Only | Reference only. |
| [`frknaykc/SecOps-Google-Dork-Collection`](https://github.com/frknaykc/SecOps-Google-Dork-Collection) | SecOps Collection (`github_repo`) | Catalogue Only | Reference only. |
| [`techgaun/github-dorks`](https://github.com/techgaun/github-dorks) | GitHub Reference (`github_repo`) | Catalogue Only | Topic/reference queries only. Secret searches permanently blocked. |
| [`netlas-io/netlas-dorks`](https://github.com/netlas-io/netlas-dorks) | Passive Recon (`github_repo`) | Catalogue Only | Requires explicit asset authorization. |
| [`Zarcolio/sitedorks`](https://github.com/Zarcolio/sitedorks) | Multi-Engine (`github_repo`) | Catalogue Only | Executed via official APIs/manual links only. |

---

## 2. Deterministic Safety Boundaries

### A. Allowed Public Categories
- `username_search`: Public username and handle mentions (`site:instagram.com "{username}"`, `site:github.com "{username}"`).
- `public_profile`: Public profile discovery across platforms.
- `domain_search`: Public indexed pages and contact points on target domains.
- `document_search`: Public PDF and document references on authorized domains (`site:{domain} filetype:pdf`).
- `archive_search`: Public Wayback Machine/archive index references (`site:archive.org "{domain}"`).
- `fraud_report_search`: Public scam warning and fraud report lookups (`"{domain}" (scam | fraud | fake)`).

### B. Blocked Categories & Keywords (Permanently Prohibited)
The dork engine automatically blocks and prevents execution of:
- **Sensitive Data & Credentials**: `password`, `passwd`, `secret`, `api_key`, `apikey`, `token`, `cookie`, `private_key`, `seed_phrase`, `credential`, `dump`, `database`, `backup`, `.env`, `.sql`, `id_rsa`.
- **Exploitation & Vulnerability Testing**: `sqli`, `union select`, `xss`, `rce`, `ssrf`, `shell`, `command injection`, `exploit`, `inurl:admin`, `inurl:login`, `inurl:wp-admin`, `inurl:phpmyadmin`, `webcamXP`, `axis-cgi`.
- **Private Person Targeting & Doxxing**: `dox`, `doxbin`, `national_id`, `aadhaar`, `ssn`, `credit_card`, `cvv`.

Blocked templates are **never exposed as callable Gemini tools** or executable options in the user interface.

---

## 3. Safe Placeholders

| Placeholder | Status | Description |
|---|---|---|
| `{username}` | Allowed | Sanitized handle/username token |
| `{display_name}` | Allowed | Sanitized full/display name token |
| `{domain}` | Allowed | Validated domain name |
| `{public_url}` | Allowed | Validated public HTTP/HTTPS URL |
| `{public_profile_url}` | Allowed | Validated profile URL |
| `{organization}` | Allowed | Organization/brand string |
| `{public_email_domain}` | Allowed | Domain part of email address |
| `{hashtag}` | Allowed | Topic hashtag |
| `{password}`, `{token}`, `{api_key}`, etc. | **REJECTED** | Blocked targeting sensitive credentials |
| `{home_address}`, `{national_id}`, etc. | **REJECTED** | Blocked targeting private personal records |

---

## 4. Execution Limits & Scraper Policy

```python
MAX_DORK_QUERIES_PER_INVESTIGATION = 10
MAX_DORK_RESULTS_PER_QUERY = 10
MAX_DORK_SOURCE_DEPTH = 1
MAX_DORK_RUNTIME_SECONDS = 60
```

- **Zero Search Engine HTML Scraping**: Searches are conducted via configured search APIs (e.g. Google Custom Search Engine), local mock providers (tests), or formatted manual search links.
- **Evidence Provenance**: All search hits are converted to `indexed_reference` evidence items with standard confidence ratings and the mandatory disclaimer:
  > *"This result is a public indexed reference to the supplied clue. It does not prove that the referenced account, page, or person belongs to the target."*

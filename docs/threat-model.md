# Threat Model & Security Controls

This document details the threat vectors evaluated for the FraudTrace OSINT Agent and the technical countermeasures enforced by design.

---

## 1. SSRF & Internal Network Probing (Server-Side Request Forgery)
- **Threat**: Attacker supplies `127.0.0.1`, `localhost`, `169.254.169.254` (cloud metadata), or private RFC 1918 subnets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) to scan internal ports or steal metadata credentials.
- **Countermeasures**:
  - `app.core.ssrf.is_safe_url` validates domains and resolves DNS IPs to reject loopback, link-local, multicast, and private IPs before making outgoing HTTP calls.
  - `IPQueryAdapter.validate_ip()` enforces `ipaddress.is_global` validation client-side, rejecting private, loopback, link-local, multicast, and reserved ranges before any request is initiated.

---

## 2. API Key & Credential Leakage
- **Threat**: API keys, auth headers, and session tokens appear in system logs, database entries, API responses, or error traces.
- **Countermeasures**:
  - `app.core.secure_logging.SecretRedactingFormatter` intercepts all logger outputs and masks configured API keys with `[REDACTED]`.
  - Sensitive input types (passwords, cookies, session tokens, OTPs) are blocked by safety validation at input creation time.
  - External adapter discovery endpoint (`GET /api/providers`) returns boolean configuration flags only and never serializes raw keys.
  - Raw JSON responses are scrubbed before saving into the SQLite cache.

---

## 3. Prompt Injection & Untrusted External Web Text
- **Threat**: External search snippets, page titles, or API error messages contain prompt-injection payloads attempting to alter LLM instructions or fabricate factual findings.
- **Countermeasures**:
  - Every external finding is marked as `unverified_lead` with `low` initial confidence.
  - Grounded reporting requires explicit citation of verified `evidence_id` items.
  - External text is treated strictly as untrusted data.

---

## 4. Quota Exhaustion & Unintended Billing
- **Threat**: Rapid querying exhausts free tier limits or triggers cloud billing.
- **Countermeasures**:
  - `ALLOW_BILLABLE_SERVICES=false` acts as a hard barrier refusing queries when free tiers are depleted.
  - Response caching (`data/osint_cache.db` and `data/google_cse_cache.db`) stores responses with configurable TTLs (`OSINT_CACHE_TTL_SECONDS`), ensuring identical queries do not consume quota.
  - Strict run budgets (`MAX_QUERIES_PER_RUN`, `MAX_EXTERNAL_REQUESTS_PER_RUN`).

---

## 5. Privacy & Surveillance Prevention
- **Threat**: Misuse of the tool for mass surveillance, non-consensual tracking, or unauthorized personal searches.
- **Countermeasures**:
  - Mandatory lawful authorization acknowledgement before creating cases.
  - Strict scope: No dark-web lookups, no breached password searches, no credentialed scraping, no fake accounts.
  - Medium-risk external lookups require explicit user confirmation.
  - Forbidden relationship types (`same_person`, `confirmed_identity`) strictly rejected by `correlation_graph.py`.
  - Evidence lifecycle requires human analyst action (`actor_type="human"`) for approvals.

---

## 6. STRIDE Matrix Summary
| STRIDE Category | Mitigations Enforced |
|---|---|
| **Spoofing** | Disclaimers mandate leads != identity proof. RDAP and DNS checks resolve authoritative roots. |
| **Tampering** | Automated prompt injection testing (`test_prompt_injection_defense.py`) ensures external text cannot alter policy or trigger execution. |
| **Repudiation** | Immutable audit trail ledger (`audit_trail.py`) logs all actions, timestamps, and actor IDs. |
| **Information Disclosure** | `sensitive_data_policy.py` detects and redacts secrets before storage. Minimal metadata returned for breach notifications. |
| **Denial of Service** | `MAX_QUERIES_PER_RUN=10` budget cap and 10s request timeouts prevent unbounded resource consumption. |
| **Elevation of Privilege** | AI actors are restricted from evidence approval (`evidence_lifecycle.py`). |

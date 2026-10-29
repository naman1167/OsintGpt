# Breach-Notification Boundary & Sensitive-Data Safety Architecture

## Overview
FraudTrace establishes a strict safety boundary protecting against credential dumps, dark-web databases, leaked passwords, API keys, and unauthorized breach searching.

## Key Principles & Safety Boundaries
1. **Strictly Blocked Leak / Credential Services**: `DeHashed`, `IntelX`, `LeakCheck`, `Snusbase`, `Hudson Rock`, `HaveIBeenPwned credential search`, `HaveIBeenSold`, `BreachDirectory`, and unauthorized Telegram/Discord leak bots are **BLOCKED BY POLICY**. They return `None` from the executable registry.
2. **Sensitive Data Filtering & Redaction**:
   - `sensitive_data_policy.py` detects API keys, Bearer tokens, JWTs, passwords, credential dump lines (`email:pass`), credit card numbers (Luhn validated), SSNs, seed phrases, and database URIs before storage.
   - Any matching input returns status `sensitive_data_rejected`.
   - Log files replace sensitive strings with `[REDACTED_<CATEGORY>]`.
3. **Authorization Scope Gate**: Lookups via `hibp_notification` require explicit case authorization scope (`own_account`, `authorized_incident_response`, `victim_assistance`, `training_lab`).
4. **Single-Email Constraint**: Multi-email / bulk searching is prohibited.
5. **Minimal Exposure Metadata**: `hibp_notification` returns minimal breach titles and dates only. Zero passwords, hashes, secrets, or records.
6. **Non-Accusatory Wording Policy**:
   > "This result indicates that the queried email may have appeared in a provider-indexed breach notification. It does not prove current account compromise, ownership, identity, or wrongdoing."

## Tools & Engines
- `sensitive_data_policy.py`: Sensitive data validation, Luhn check, bulk email list detection, and log redaction.
- `sensitive_lookup_policy.py`: Case authorization scope validation, single-email constraint, and per-case budget cap.
- `hibp_notification`: HaveIBeenPwned v3 exposure notification adapter. Disabled by default (`ENABLE_HIBP=false`).

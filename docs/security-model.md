# FraudTrace OSINT Agent — Security Model

## Core Philosophy
FraudTrace operates under a defensive, privacy-preserving, zero-surveillance architecture. It is designed to assist victims and authorized investigators in gathering public intelligence without violating platform policies or human privacy.

---

## 1. Safety Boundaries & Excluded Vectors
- **NO Private Account Access**: No scraping or bypass of private profiles, paywalls, or authentication gates.
- **NO Mass Enumeration or Active Port Scanning**: Tools like Nmap, Masscan, and automated port scanners are excluded.
- **NO Credential or Leak Searches**: Leaked credential databases (`DeHashed`, `IntelX`, `LeakCheck`, `Snusbase`, `Hudson Rock`, `BreachDirectory`) and Telegram leak bots are **BLOCKED BY POLICY**.
- **NO Biometric Facial Identification**: Automated facial recognition matching against public databases is unsupported and blocked.
- **NO Automatic Abuse Reporting**: Abuse reporting links are provided as manual investigator launchers only.

---

## 2. Input Safety & Sensitive Data Filtering
- `sensitive_data_policy.py` detects and rejects:
  - Passwords and credential dumps (`user:pass` / `email:pass`).
  - API keys, JWTs, Bearer tokens, and session cookies.
  - Credit card PANs (Luhn validated) and SSNs.
  - Private keys and cryptocurrency BIP-39 mnemonic seed phrases.
  - Bulk email lists (>3 emails).
- Redacted strings are masked with `[REDACTED_<CATEGORY>]` in audit trails and logs.

---

## 3. Human Approval Gate
- Evidence state transitions to `approved` or `rejected` strictly require human analyst action (`actor_type="human"`).
- AI actors cannot finalize approvals or invent confidence scores.
- Rejections require a mandatory written analyst reason.

---

## 4. Network Safety & SSRF Defenses
- SSRF prevention via `safe_url_resolver.py`:
  - Blocks loopback (`127.0.0.0/8`, `::1`), private ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local (`169.254.0.0/16`), carrier-grade NAT, and cloud metadata IPs (`169.254.169.254`).
  - DNS rebinding protection re-checks resolved IP prior to connection.
  - Max redirect hops capped at 3.

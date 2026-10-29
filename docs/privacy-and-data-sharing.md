# Privacy, Data Sharing & Masking Policy

FraudTrace implements strict defense-in-depth controls to protect personal identifiable information (PII) throughout the investigation workflow.

---

## 1. Phone Number Masking in Observability & Logs

To prevent accidental data leakage across terminal logs, centralized logging sinks, or APM monitoring tools:

- Full phone numbers in log messages are automatically intercepted by `SecretRedactingFormatter`.
- Numbers are masked preserving only the country prefix and last two digits (e.g. `+16502530000` -> `+1******00`, `+919876543210` -> `+91********10`).
- Database report titles avoid raw phone numbers.

---

## 2. External Data Minimization

When an external cloud provider (e.g. Abstract Phone, Numverify, NumLookup, Veriphone) is enabled:

1. **Target Minimization**: Only the normalized phone digits are transmitted.
2. **Context Isolation**: Case titles, investigator notes, suspect hypotheses, and database IDs are **never** shared.
3. **Explicit Operator Confirmation**: The operator is shown the exact provider and data payload before dispatching queries.
4. **Local Response Caching**: Responses are cached in `data/osint_cache.db` for `OSINT_CACHE_TTL_SECONDS` (24h) to avoid burning quotas on duplicate queries.
5. **No Secret Leakage**: API keys and tokens are loaded strictly from environment variables and redacted from responses and logs.

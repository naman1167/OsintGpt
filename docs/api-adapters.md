# OSINT API Adapters Guide

FraudTrace OSINT Agent provides a modular, typed adapter framework (`OSINTToolProvider`) that allows integrating external intelligence sources safely without changing core orchestration logic.

---

## Architecture Overview

All external tools implement the `OSINTToolProvider` protocol defined in `app.tools.osint_base`:

```python
class OSINTToolProvider(Protocol):
    metadata: OSINTToolMetadata

    async def health_check(self) -> bool: ...

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput: ...
```

### Key Components

1. **`OSINTToolMetadata`**: Defines provider name, risk level (`low`, `medium`, `high`), required keys, rate limits, terms URLs, and mandatory disclaimer text.
2. **`OSINTToolInput`**: Encapsulates `input_type` (e.g. `ip`, `email`), `value`, `case_id`, and `user_confirmed` boolean.
3. **`OSINTToolOutput`**: Encapsulates structured execution status, `evidence_items` (`list[OSINTEvidenceData]`), cache state, and errors.
4. **Structured Status Values**:
   - `success`: Lookup completed with findings.
   - `partial`: Incomplete results or warning returned.
   - `not_configured`: Tool is disabled or missing required API key.
   - `rate_limited`: Rate limit threshold exceeded.
   - `quota_exceeded`: Daily or monthly quota exhausted.
   - `blocked`: Forbidden / unauthorized API key.
   - `timeout`: Network request timed out (after bounded retries).
   - `error`: Client or parsing error.
   - `not_checked`: Execution stopped because user confirmation was required.

---

## Implemented Adapters

### 1. IPQuery (`app.tools.adapters.ipquery_adapter.py`)
- **Input**: `ip` (IPv4 or IPv6)
- **Validation**: Rejects private, loopback, multicast, and link-local addresses.
- **Risk Level**: `low`
- **Output**: Approximate city/country geolocation, ASN, ISP, VPN/Tor/Proxy flags.

### 2. Hunter.io (`app.tools.adapters.hunter_adapter.py`)
- **Input**: `email`
- **Validation**: Syntactic email check.
- **Risk Level**: `medium` (requires explicit confirmation before dispatching query).
- **Output**: SMTP deliverability status, score, disposable and webmail domain flags, MX record check.

---

## Writing a New Adapter

To implement a new adapter:

1. Create `app/tools/adapters/my_adapter.py`.
2. Inherit from `OSINTToolProvider` and populate `metadata`.
3. Validate inputs thoroughly using Pydantic / standard library modules.
4. Use `httpx.AsyncClient` with a maximum 10-second timeout and bounded exponential retry (max 2 retries).
5. Integrate caching via `app.tools.adapters.cache`.
6. Return `OSINTToolOutput` with appropriate status and `OSINTEvidenceData` items.
7. Register the adapter class in `app/tools/registry.py` under `OSINT_ADAPTERS`.
8. Write comprehensive mocked unit tests in `tests/`.

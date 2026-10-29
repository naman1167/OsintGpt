# Security Review Report (MVP)

## Summary of Findings & Mitigations

| Threat Vector | Assessment | Mitigation Applied | Residual Risk |
|---|---|---|---|
| **SSRF / Internal Network Probing** | High | `safe_url_resolver.py` blocks private IPs, loopbacks, link-local, cloud metadata (`169.254.169.254`), and enforces DNS rebinding IP validation. Max redirect hops = 3. | Low |
| **Prompt Injection via OSINT Text** | Medium | All external text from snippets, titles, DNS TXT, OCR, and breach metadata is treated as untrusted data. Orchestrator and Claim Ledger validate inputs with hardcoded logic rather than LLM prompts. | Low |
| **Credential & Leaked DB Probing** | High | All leak services (`DeHashed`, `IntelX`, `LeakCheck`, `Snusbase`, `Hudson Rock`, `BreachDirectory`, leak bots) are BLOCKED BY POLICY and return `None` from registry. | Zero |
| **Accidental Secret / Token Persistence** | High | `sensitive_data_policy.py` detects and rejects API keys, passwords, dump lines, card PANs, SSNs, and seed phrases before DB ingestion. | Low |
| **Unsafe Subprocess Calls** | Medium | Subprocess executions (e.g. Sherlock CLI) use `asyncio.create_subprocess_exec` with explicit arguments list and no `shell=True`. | Low |
| **Unbounded Query / Resource Exhaustion** | Medium | `MAX_QUERIES_PER_RUN=10` budget cap and per-case HIBP query limits (max 5) enforced centrally in orchestrator loop. | Low |
| **Autonomous Guilt / Identity Assertion** | Medium | Confidence Engine sets strict ceilings. Claims must link to evidence IDs. Forbidden relationship types (`same_person`, `confirmed_identity`) raise exceptions. Mandatory non-accusatory disclaimers on reports. | Zero |

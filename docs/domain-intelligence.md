# Domain, DNS & RDAP Intelligence: Technical Specification

## 1. Overview & Defensive Scope

The FraudTrace **Domain / DNS / RDAP Intelligence** framework provides passive technical infrastructure discovery and standardized domain lifecycle validation for online fraud investigations.

### Core Guarantees:
1. **100% Passive Operation**: Zero active port scanning, network banner grabbing, zone transfer exploitation (`AXFR`), or brute-force subdomain dictionary fuzzing.
2. **Standardized Registrations via RDAP**: Uses standardized IANA bootstrap resolution (RFC 9082/9083) over encrypted HTTPS instead of brittle, unstandardized port-43 WHOIS scraping.
3. **Strict Registrant Privacy & PII Redaction**: Personal names, physical addresses, personal telephone numbers, and individual registrant emails are automatically scrubbed and excluded from evidence items and logs.
4. **Non-Accusatory Email Authentication**: Missing SPF, DMARC, or DKIM records are reported as technical configuration observations, never as proof of malicious fraud or criminal intent.
5. **Opt-In DKIM Only**: DKIM record lookups are only performed when the investigator explicitly supplies a known selector (e.g. `google._domainkey.example.com`).
6. **Prompt Injection Data Isolation**: DNS TXT and RDAP record strings are treated as untrusted data strings and decoded with strict schema bounds.

---

## 2. Integrated Adapters & Capabilities

| Adapter Name | Provider | Technology | Auth Required | Cache TTL | Capabilities |
|---|---|---|---|---|---|
| **`dns_domain`** | Local Resolver | `dnspython` | None (Zero Key) | 3600s (1 hr) | `A`, `AAAA`, `MX`, `NS`, `TXT`, `SPF` summary, `DMARC` policy, opt-in `DKIM` |
| **`rdap`** | IANA RDAP Bootstrap | Standardized HTTPS | None (Zero Key) | 86400s (24 hr) | Registrar name, creation timestamp, update timestamp, expiration date, active status codes |

---

## 3. Passive Email Authentication Posture

### SPF Evaluation (`v=spf1 ...`)
- Detects the existence of an SPF TXT record at the root domain.
- Extracts published mechanisms (`ip4`, `include`, `redirect`, `~all`, `-all`).
- *Caveat*: SPF configuration specifies permitted outbound mail servers; its absence does not confirm fraudulent identity.

### DMARC Policy Evaluation (`_dmarc.<domain>`)
- Resolves TXT record at `_dmarc.<domain>`.
- Extracts enforcement policy:
  - `p=none`: Monitoring mode (unrestricted delivery).
  - `p=quarantine`: Suspicious mail redirected to spam/junk.
  - `p=reject`: Fraudulent sender envelopes dropped by receiver.
- *Caveat*: Many legitimate small businesses or newly registered domains have not deployed DMARC yet.

### Opt-In DKIM Verification (`<selector>._domainkey.<domain>`)
- Requires the investigator to explicitly provide a known email selector (extracted from a received email header).
- Never attempts brute-force dictionary enumeration of selector names.

---

## 4. Confidence & Evidence Posture

- **Technical DNS Findings**: Rated **High** for direct authoritative record presence, but explicitly carries no proof of domain ownership.
- **RDAP Lifecycle Metadata**: Rated **High** for registration dates and registrar allocations, with mandatory notice that ownership transfers may have occurred over time.
- **Domain Identity / Intent**: **Unsupported**. FraudTrace never generates automated conclusions regarding the physical identity or criminal intent of a domain registrant.

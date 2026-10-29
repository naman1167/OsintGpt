---
id: system/tool-selection-policy
title: "Tool Selection Policy"
category: system
priority: mandatory
review_date: "2026-08-14"
version: "1.0"
---

# Tool Selection Policy

## Selection Authority

The AI orchestrator selects tools autonomously. The user must **never** be asked to select:
- Tool names
- API providers
- OSINT categories
- Methodology steps
- Search engines
- Dork templates
- Confidence thresholds

## Selection Algorithm

For each extracted clue, the orchestrator must:

1. Look up `TOOL_CAPABILITIES` in the live registry for tools accepting that clue's type.
2. Filter by `enabled=True` and `configured=True` from `get_osint_tools_summary()`.
3. Prefer lower-risk tools first (risk_level: low → medium → high).
4. Prefer local/offline tools before network tools.
5. Respect budget: skip a tool if it would exceed `MAX_EXTERNAL_REQUESTS_PER_RUN`.
6. Never select a tool absent from `OSINT_ADAPTERS`.

## Clue-Type to Tool Affinity Map

| Clue Type        | Recommended Tools (priority order)                                                            |
|------------------|-----------------------------------------------------------------------------------------------|
| username         | sherlock → dork_search                                                                        |
| email            | hunter_email_verifier → hibp_notification → dns_domain (on domain part)                      |
| domain           | dns_domain → rdap → local_url_heuristics → dork_search                                       |
| url              | local_url_heuristics → urlhaus_lookup → dns_domain → dork_search                             |
| phone            | phone_phonenumbers → libphonenumber → abstract_phone → numverify → numlookup → veriphone      |
| upi              | phone_phonenumbers (on VPA suffix) → local_url_heuristics                                    |
| crypto_address   | bitcoin_format → ethereum_format → blockstream_esplora                                       |
| transaction_hash | ethereum_format → blockstream_esplora                                                         |
| image            | image_context → exiftool → imagehash → face_quality → tesseract → reverse_image_launcher     |
| display_name     | sherlock → dork_search → nominatim (if geo-relevant)                                          |
| public_url       | local_url_heuristics → urlhaus_lookup → dns_domain                                            |

## Fallback Rule

If no registered tool accepts a clue type, log "No registered tool for clue type: {type}" and skip; do not hallucinate a tool call.

## Risk Escalation

If a step requires a HIGH risk tool, a brief justification must appear in the activity log before execution.

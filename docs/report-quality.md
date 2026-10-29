# Report Quality, Evidence Provenance, Correlation Graph & Human Review Architecture

## Overview
FraudTrace provides a reproducible, auditable, explainable, and false-positive-safe OSINT investigation framework.

## Key Principles & Architectural Controls
1. **Evidence Provenance & Lifecycle**:
   - Explicit state transitions: `unreviewed` → `reviewed` → `approved` / `rejected` | `needs_more_context` | `contradicted` | `expired`.
   - **Human Approval Gate**: ONLY human analysts (`actor_type="human"`) can approve or reject evidence. AI actors are restricted to `reviewed` or `needs_more_context`.
   - **Mandatory Rejection Rationale**: Rejection requires a written analyst reason string.
   - All state transitions produce immutable audit log entries.
2. **Claim Ledger**:
   - Maps report narrative statements to backing evidence IDs.
   - Factual claims (`claim_type="fact"`) WITHOUT evidence IDs are automatically reclassified to `analysis`.
3. **Correlation Graph**:
   - Explicit evidence relationship edges (`same_exact_username`, `same_variant_username`, `same_public_url`, `same_domain`, `same_image_hash`, `same_transaction_reference`, `mentions`, `links_to`, `contradicts`, `possible_association`).
   - **Forbidden Automatic Identity Types**: `same_person`, `confirmed_identity`, `same_owner`, `same_home_address`, `same_phone_subscriber` are strictly prohibited.
   - Graph exportable as JSON and Mermaid TD diagrams.
4. **Explainable Confidence Engine**:
   - Evaluates multi-source evidence, recency, exact vs approximate match, human review status, and contradictions.
   - Enforces score ceilings (e.g. username-only = low, single abuse report = source claim, technical DNS/phone = technical observation).
   - Generates human-readable score explanations.
5. **Prompt-Injection Defense**:
   - Treats external web snippets, DNS records, OCR text, and breach titles as raw data. Injection payloads cannot trigger tools or alter policies.

## Wording Requirements
- "This is a public-source lead, not identity proof."
- "No result means no result was found in the searched sources during this run."
- "A technical/provider result does not establish ownership, identity, location, or wrongdoing."
- "Human verification is required before acting on this finding."

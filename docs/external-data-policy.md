# External Data Handling & Privacy Policy

FraudTrace is designed from the ground up to minimize external exposure, enforce local processing, and eliminate accidental data leakage.

---

## 1. Local-First Processing Architecture

Whenever an analysis task can be performed locally without external API calls, FraudTrace mandates local execution:

- **Phone Normalization**: Handled 100% locally via Google's `libphonenumber` library.
- **Image Metadata Extraction**: Handled 100% locally via `Pillow` (EXIF/IPTC tags).
- **Image Hashing**: Handled 100% locally (SHA-256 and perceptual dHash/aHash).
- **OCR Text Extraction**: Handled 100% locally via `Tesseract OCR`.
- **Image Quality & Framing**: Handled 100% locally.
- **Link Graph Compilation**: Handled 100% locally via `NetworkX`.

---

## 2. External Request Governance

For the few tasks requiring external intelligence (search dorking, IP intelligence, email deliverability):

1. **Target Data Minimization**:
   - Only the exact normalized query value (e.g. IP or email) is transmitted.
   - Case titles, investigator notes, database IDs, and authorization details are **never** transmitted to third parties.

2. **Secret Redaction**:
   - API keys are injected at runtime from environment variables and automatically scrubbed from database entries, HTTP responses, and application logs.

3. **Quota & Cost Guardrails**:
   - Hard billing barrier (`ALLOW_BILLABLE_SERVICES=false`) prevents fee accumulation.
   - Local SQLite response caching (`OSINT_CACHE_TTL_SECONDS`) eliminates duplicate external queries.

4. **Operator Consent Gate**:
   - Medium-risk tools (external email deliverability verification) require explicit operator confirmation before query dispatch.

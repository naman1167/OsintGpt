# Provider & Tool Verification Process

Before adding any new external tool or library to the FraudTrace verified adapter registry, the following 12-step review process must be executed and recorded:

---

## 12-Step Verification Checklist

1. **Official Source Verification**:
   - Locate the official canonical repository, API documentation, or developer portal.
   - Verify publisher authenticity (avoid unofficial forks, mirrors, or scrapers).

2. **Maintenance & Release Check**:
   - Review the latest release/commit timestamp.
   - Disqualify abandoned, unmaintained, or archived repositories.

3. **Software License & Terms Compliance**:
   - Verify permissive or standard open-source license (MIT, Apache-2.0, BSD).
   - Review developer Terms of Service for commercial, automated, or investigative restrictions.

4. **Pricing, Cost & Quota Transparency**:
   - Record exact free-tier limits, request rate caps, and billing structures.
   - Tools with opaque pricing or automatic credit-card billing triggers must remain disabled.

5. **Authentication & Secret Management**:
   - Document whether authentication tokens or keys are required.
   - Ensure keys are configured via environment variables and never logged or stored in the database.

6. **Network & SSRF Safety**:
   - Confirm outgoing calls cannot be abused to target private, loopback, or internal networks.
   - Verify that all endpoints conform to strict input normalization.

7. **Privacy & Data Retention Policy**:
   - Determine what target data is transmitted to the third party.
   - Prohibit tools that retain or train models on investigative clue submissions.

8. **Automation Legality & Policy**:
   - Confirm that the provider explicitly permits automated API access.
   - Strictly prohibit credentialed scraping, login bypasses, or CAPTCHA solvers.

9. **Risk Level Assignment**:
   - Assign `low` (passive unauthenticated or local), `medium` (authenticated external query requiring user confirmation), or `high` (active scanning / restricted).

10. **Catalogue Entry Registration**:
    - Add typed entry into `app/catalogue/tool_catalogue.py` with all verification fields populated.

11. **Deterministic Mock & Offline Unit Tests**:
    - Build a unit test suite mocking all network interactions with 100% offline isolation.

12. **Explicit Operator Authorization**:
    - Keep newly integrated external adapters disabled by default (`ENABLE_<TOOL>=false`) until explicitly enabled by the human operator.

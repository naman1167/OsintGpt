# Email / Username / Public Social Profile Correlation Architecture

## Overview
FraudTrace provides a defensive, privacy-preserving framework for public username correlation, profile URL discovery, and social evidence aggregation.

## Key Principles & Safety Boundaries
1. **Public Data Only**: Searches are strictly restricted to public profile pages and allowlisted platforms. Private profile bypass, login automation, and fake-account creation are strictly prohibited.
2. **Investigative Leads Only**: A username match is an investigative lead, NOT proof of real-world identity. Usernames can be registered by independent individuals on different platforms.
3. **No Private API Scraping**: No automated scraping of password reset forms, OTP flows, or private search endpoints.
4. **Isolated Subprocess Execution**: Subprocess invocations (e.g. Sherlock CLI) run via `asyncio.create_subprocess_exec` without shell parameters, enforced by strict timeouts and output caps.
5. **Confidence & Contradiction Policy**: Confidence levels (`low`, `medium`, `high`) are assigned based on multi-source signals. Contradictions explicitly lower confidence. Human analyst review is required before elevating confidence.

## Integrated Tools & Engines
- `sherlock` ([`sherlock_adapter.py`](../app/tools/adapters/sherlock_adapter.py)): Public username lookup across allowlisted platforms. Disabled by default (`ENABLE_SHERLOCK=false`), requiring explicit confirmation.
- `social_correlation` ([`social_correlation.py`](../app/core/social_correlation.py)): Core normalization, variant generation, profile deduplication, relationship evaluation, and human review status transitions.

## Catalogue-Only Reference Tools
- `maigret`, `whatsmyname`, `blackbird`, `holehe`, `emailrep`, `wayback_cdx`. Kept non-executable pending individual service verification and explicit approval.

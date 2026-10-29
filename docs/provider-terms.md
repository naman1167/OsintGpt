# Provider Terms of Service & Privacy Notes

This document describes the external OSINT data providers integrated into FraudTrace OSINT Agent, their official terms, rate limits, privacy considerations, and appropriate usage boundaries.

---

## 1. Google Custom Search JSON API
- **Provider**: Google LLC
- **Service**: Programmable Search Engine / Custom Search JSON API
- **Terms of Service**: [Google APIs Terms of Service](https://developers.google.com/terms)
- **Documentation**: [Google Custom Search JSON API Overview](https://developers.google.com/custom-search/v1/overview)
- **Free Tier**: 100 queries per day.
- **Billing Protection**: Hard guarded by `ALLOW_BILLABLE_SERVICES=false` in FraudTrace to prevent accidental charges.
- **Privacy Considerations**: Only target queries (site-restricted dorks) are sent. No user identities, session credentials, or case notes are transmitted.

---

## 2. IPQuery Intelligence
- **Provider**: IPQuery (https://ipquery.io)
- **Service**: Public IP geolocation, ASN, ISP, and risk indicators.
- **Terms of Service**: [IPQuery Terms & Privacy](https://ipquery.io)
- **Rate Limits**: 60 requests per minute on free tier.
- **Privacy Considerations**: Only the queried public IP address is sent. Private (RFC 1918), loopback, link-local, multicast, and reserved addresses are strictly blocked client-side.
- **Limitations & Disclaimers**: Geolocation is strictly approximate (city/ISP level). ASN and ISP info reflect network routing infrastructure, not human identity or physical address.

---

## 3. Hunter.io Email Verifier
- **Provider**: Hunter Web Services, Inc.
- **Service**: Email deliverability verification and domain mail records check.
- **Terms of Service**: [Hunter.io Terms of Service](https://hunter.io/terms-of-service)
- **Privacy Policy**: [Hunter.io Privacy Policy](https://hunter.io/privacy-policy)
- **Rate Limits**: Free tier provides 25 monthly searches/verifications.
- **Risk Level**: Medium (requires explicit user confirmation prior to execution).
- **Privacy Considerations**: Transmits only the candidate email address for SMTP/MX verification. Does not search arbitrary individuals by personal names.
- **Limitations & Disclaimers**: Verifies domain deliverability and SMTP responses only. Deliverability does not prove account ownership, control, or culpability by any individual.

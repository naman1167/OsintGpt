# Post-MVP Feature Roadmap

This document outlines potential future enhancements for FraudTrace beyond the initial MVP release.

---

## 1. Advanced Graph & Visualizations
- Interactive node-link graph visualization with Cytoscape.js or D3.
- Timeline visualization for case events, domain lifecycles, and transaction sequences.
- Clustering and community detection algorithms for complex fraud rings.

---

## 2. Additional Verified Passive Data Adapters
- Certificate Transparency log monitors (e.g. crt.sh) with rate-limiting and passive caching.
- Passive DNS telemetry integrations (e.g. VirusTotal Passive DNS, SecurityTrails) subject to API key presence and read-only quotas.
- Tor/I2P bridge status checkers (passive infrastructure checks only, no dark-web scraping).

---

## 3. Collaborative Multi-Analyst Features
- Role-based access control (RBAC): Investigator, Senior Reviewer, Auditor.
- Multi-analyst peer-review workflows for evidence approval.
- Team workspace sharing and encrypted case export bundles.

---

## 4. Enhanced Report Customization
- PDF export template with customizable agency headers and case classification banners.
- STIX/TAXII 2.1 threat intelligence bundle export.
- Integration with MISP (Malware Information Sharing Platform) for defensive sharing.

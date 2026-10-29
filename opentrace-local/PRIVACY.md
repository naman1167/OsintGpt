# Privacy Policy & Ethical Boundaries — OpenTrace Local

OpenTrace Local is built for lawful fraud evidence collection, authorized security research, academic study, and journalism. It is explicitly engineered to prevent stalking, doxxing, harassment, and privacy violations.

---

## 1. Privacy Guarantees

1. **Zero Phone-Home / Zero Telemetry**:
   - OpenTrace Local sends zero telemetry, error analytics, or diagnostic reports to any central server.
   - All database records and logs reside exclusively on your local host.
2. **Three Explicit Scan Modes**:
   - **`Offline evidence analysis`**: Zero outgoing network traffic. Local file parsing, EXIF extraction, SHA-256 and pHash calculations.
   - **`Local-tools scan`**: Safe subprocess execution of local tools (Sherlock, Maigret). Accesses public websites directly; zero wordlists, zero bulk mode, 1 target per scan.
   - **`Approved external scan`**: External API calls (Wayback, VirusTotal, URLScan). Requires an explicit interactive approval screen displaying estimated calls and public visibility warnings.
3. **No Identity Claims**:
   - Technical correlations (such as matching usernames or similar avatars) are probabilistic leads, never legal identity proof.
   - Every finding stores `identity_claim: false`.
   - The image module never performs facial recognition or asserts real-world identity.
4. **Data Minimization & Auto-Purge**:
   - Temporary file uploads and raw API responses are automatically deleted after the configured retention window (default 24 hours).
   - Case data and evidence can be deleted permanently at any time via the UI or API.

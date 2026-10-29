# Threat Intelligence & Reputation Framework

## 1. Integrated Threat Adapters

### abuse.ch URLhaus (`urlhaus_lookup`)
- **Type**: Passive Query Adapter (Disabled by Default).
- **Endpoint**: `https://urlhaus-api.abuse.ch/v1/` (`/url/` and `/payload/`).
- **Capabilities**: Checks whether a URL or SHA-256/MD5 payload hash is indexed in active malware distribution telemetry.
- **Safety**: Zero file uploads, zero malware payload downloads, and zero automated report submissions.
- **Cache**: SQLite-backed caching (default 24 hours) to prevent redundant queries.

---

## 2. Cryptographic File Hashing (`file_hash`)

- **Supported Hashes**: SHA-256, SHA-1, MD5.
- **Processing**: Executed 100% locally in streaming 64KB chunks.
- **File Size Bounds**: Rejects files exceeding `MAX_IMAGE_SIZE_BYTES` (default 10 MB).
- **Safety**: Local files are never transmitted to external cloud services or executed.

---

## 3. Threat Classification & Evidence Rules

- **Positive Threat Hit**: High confidence observation indicating community-reported malware distribution activity.
- **No Results Found**: Low confidence clean indication. **Mandatory Caveat**: Newly registered lure URLs or targeted phishing sites often do not appear in public feeds immediately.
- **Attribution Disclaimer**: Threat intelligence identifies observed infrastructure only; it never confirms the real-world identity or legal responsibility of a server operator.

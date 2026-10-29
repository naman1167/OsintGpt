# OSINT Tool Catalogue & Registry

FraudTrace maintains a structured, verified tool catalogue across 18 OSINT functional categories.

---

## 1. Integration Tiers

Every tool in the catalogue is classified into one of four integration tiers:

1. **`verified_adapter`**:
   - Live or local adapter whose documentation, license, terms, maintenance status, and unit tests have been vetted.
   - Fully integrated with typed inputs, bounded execution, and evidence deduplication.
2. **`catalogue_only`**:
   - Documented reference tool.
   - Strictly cannot be executed by automated orchestration or AI models.
3. **`mock`**:
   - Deterministic fixture-based adapter used for offline regression and policy validation.
4. **`blocked`**:
   - Explicitly prohibited due to legal, privacy, terms-of-service, or ethical violations (e.g. Social Mapper).

---

## 2. Currently Verified Adapters (Phase 3)

| Adapter | Capability | Risk Level | Execution Environment | Inputs | Outputs |
|---|---|---|---|---|---|
| **Google CSE** | Web Search | Low | Official API | `search_query`, `username` | Web search mentions |
| **Hunter.io** | Email Deliverability | Medium | Official API | `email` | SMTP/MX deliverability |
| **IPQuery** | IP Intelligence | Low | Public API | `ip` | City/ISP, ASN, VPN flags |
| **libphonenumber** | Phone Metadata | Low | Local Library | `phone` | E.164, Country, Carrier, Line Type |
| **ExifTool / PIL** | EXIF Metadata | Low | Local File | `image_ref` | Camera, Timestamps, Dimensions, GPS |
| **ImageHash** | Hashes & Perceptual | Low | Local File | `image_ref` | SHA-256, dHash, aHash |
| **Tesseract OCR** | Text Extraction | Low | Local Binary | `image_ref` | Extracted text lines |
| **Face Quality** | Detection & Quality | Low | Local Processing | `image_ref` | Sharpness, Luminance, Quality |
| **NetworkX Graph** | Case Link Analysis | Low | Local Database | `case_id` | Nodes, Edges, Graph Density |

---

## 3. Catalogued Categories

1. **Public Web Search**: Google Custom Search, Bing Web Search API.
2. **Username / Profile Discovery**: Sherlock, Maigret, WhatsMyName, Blackbird, Awesome OSINT, Cyber Detective.
3. **Email Validation & Domain Intelligence**: Hunter.io, HIBP, holehe, h8mail, theHarvester, OWASP Amass, SpiderFoot.
4. **Phone Validation & Metadata**: libphonenumber, Numverify, NumLookupAPI, Abstract Phone API.
5. **IP & ASN Intelligence**: IPQuery, MaxMind GeoLite2, RDAP, dnspython.
6. **Image Forensics & Metadata**: ExifTool, Pillow, ImageMagick, FotoForensics.
7. **Perceptual Image Hashing**: imagehash (dHash, aHash, SHA-256).
8. **OCR & Text Extraction**: Tesseract OCR.
9. **Face Detection & Quality**: Local Face Quality Check, CompreFace, InsightFace, MediaPipe, Social Mapper (*Blocked*).
10. **Threat Intelligence**: URLhaus, MalwareBazaar, PhishTank, VirusTotal, AbuseIPDB.
11. **Crypto Public Ledger**: Blockchair, Etherscan, Bitcoin Abuse.
12. **Geographic / Maps**: OpenStreetMap, Nominatim, Overpass API, Reverse image launchers.
13. **Archives**: Wayback Machine CDX, Common Crawl.
14. **Graph Analysis**: NetworkX, Cytoscape.js, Maltego.

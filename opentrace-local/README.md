# OpenTrace Local — Privacy-Preserving OSINT Investigation Assistant

OpenTrace Local is a local-first, privacy-preserving OSINT investigation assistant built for lawful scam evidence collection, public-source research, fraud reporting, authorized security research, and CTFs.

---

## 🛡️ Key Principles & Guardrails

1. **Local-First Binding**:
   - Backend binds strictly to `127.0.0.1`.
   - Frontend binds strictly to `localhost`.
   - Docker Compose configuration disables public network exposure.
2. **Three Distinct Scan Modes**:
   - **`Offline evidence analysis`**: Zero outgoing network traffic. Local file parsing, EXIF extraction, and SHA-256 / pHash calculations via ExifTool.
   - **`Local-tools scan`**: Safe subprocess execution of local tools (Sherlock, Maigret). Queries public websites directly; zero wordlists, zero bulk mode, 1 target per scan.
   - **`Approved external scan`**: External API calls (Wayback Machine, VirusTotal, URLScan.io). Requires an explicit interactive approval screen displaying estimated calls and public visibility warnings.
3. **Deterministic Confidence & Source Backing**:
   - Evidence labels: `observed`, `corroborated`, `possible_lead`, `unverified`, `contradicted`.
   - Corroboration requires $\ge 2$ independent source URLs or independent datasets.
   - Hard invariant: Every finding stores `identity_claim: false`. No face recognition, no legal identity claims.
4. **Human Verification Checkpoint & CAPTCHA Policy**:
   - This feature only relays challenges to the authorized human operator running the tool. It does not automate or bypass verification. Respect each target site's terms of service.
   - Zero anti-CAPTCHA services, ML solvers, OCR, or token injection.
   - Solved session cookies are used strictly to resume the single paused request and are discarded immediately after single use.
5. **Scam Evidence Pack Workflow**:
   - 13-step evidence compilation for official cybercrime & abuse reporting.
   - Preserves original files, computes SHA-256 digests, and formats UPI payment text without bank KYC lookups.

---

## 🔌 Tool & Provider Roster

Provider counts and statuses are calculated dynamically from implemented adapters:

| Variable | Provider | Purpose | Input | Required? | Status | Free/paid note |
|---|---|---|---|---|---|---|
| `N/A` | **ExifTool** | Image Metadata & Hashes | `image_file` | No (Offline) | Available | 100% Free / Local Binary |
| `N/A` | **Sherlock** | Public Username Search | `username` | No (Subprocess) | Available | 100% Free / Local Tool |
| `N/A` | **Maigret** | Public Username Dossier | `username` | No (Subprocess) | Available | 100% Free / Local Tool |
| `N/A` | **theHarvester** | Passive Email & Host Intel | `domain`, `email` | No (Subprocess) | Available | 100% Free / Local Tool |
| `N/A` | **Wayback Machine** | Historical Archive Snapshots | `url`, `domain` | No (Public API) | Available | 100% Free / Public API |
| `GEMINI_API_KEY` | **Gemini AI** | Chat & Indicator Extraction | Text / Clues | Optional | Optional | Free Tier (15 RPM / 1M TPM) |
| `VIRUSTOTAL_API_KEY` | **VirusTotal** | URL/Domain/IP/Hash Reputation | `domain`, `url`, `ip`, `file_hash` | Optional | Optional | Free Public API (4 req/min) |
| `URLSCAN_API_KEY` | **URLScan.io** | Public URL Scanner | `url`, `domain` | Optional | Optional | Free Tier (5000 scans/mo) |
| `ABUSEIPDB_API_KEY` | **AbuseIPDB** | IP Reputation & Abuse Score | `ip` | Optional | Optional | Free Tier (1000 checks/day) |
| `OTX_API_KEY` | **AlienVault OTX** | Threat Intelligence Pulses | `domain`, `url`, `ip`, `file_hash` | Optional | Optional | Free Community API |
| `ETHERSCAN_API_KEY` | **Etherscan** | Public Ethereum Wallet Ledger | `crypto_address` | Optional | Optional | Free Tier (5 calls/sec) |
| `BLOCKCHAIR_API_KEY` | **Blockchair** | Public Bitcoin Wallet Ledger | `crypto_address` | Optional | Optional | Free Tier / Public API |
| `BTC_COM_API_KEY` | **BTC.com** | Public Bitcoin Wallet Ledger | `crypto_address` | Optional | Optional | Free Public API |
| `PICARTA_API_KEY` | **Picarta** | Image Geolocation Estimate | `image_file` | Optional | Optional | Free Tier (100 req/day) |
| `BING_WEB_SEARCH_API_KEY` | **Bing Web Search** | Public Web Search Results | `domain`, `url`, `username` | Optional | Optional | Free Tier (1000 req/mo) |
| `BING_IMAGE_SEARCH_API_KEY` | **Bing Image Search** | Reverse Image Search Leads | `image_file` | Optional | Optional | Free Tier (1000 req/mo) |
| `GOOGLE_CUSTOM_SEARCH_API_KEY` | **Google Custom Search** | Public CSE Web Search | `domain`, `url`, `username` | Optional | Optional | Free Tier (100 req/day) |
| `NUMVERIFY_API_KEY` | **Numverify** | Phone Carrier & Formatting | `phone` | Optional | Optional | Free Tier (250 req total) |
| `VERIPHONE_API_KEY` | **Veriphone** | Phone Carrier & Country | `phone` | Optional | Optional | Free Tier (1000 req/mo) |
| `MAILBOXLAYER_API_KEY` | **Mailboxlayer** | Email Deliverability & MX | `email` | Optional | Optional | Free Tier (250 req/mo) |
| `KICKBOX_API_KEY` | **Kickbox** | Email Deliverability Check | `email` | Optional | Optional | Free Tier (100 verification credits) |
| `HIBP_API_KEY` | **Have I Been Pwned** | Breach Signal Presence | `email` | Optional | Optional | Paid (~$3.50/mo subscription) |
| `IPINFODB_API_KEY` | **IPInfoDB** | IP Geolocation & ASN | `ip` | Optional | Optional | Free Tier (2 req/sec) |
| `IPGEOLOCATION_API_KEY` | **IPGeolocation** | IP Geolocation & ASN | `ip` | Optional | Optional | Free Tier (1000 req/day) |
| `WHOISXML_API_KEY` | **WhoisXML API** | WHOIS Domain Metadata | `domain` | Optional | Optional | Free Tier (500 req/mo) |
| `IP2WHOIS_API_KEY` | **IP2WHOIS** | WHOIS Domain Lookup | `domain` | Optional | Optional | Free Tier (500 req/mo) |
| `WIGLE_API_NAME` | **WiGLE.net** | Wi-Fi Network Metadata | `wifi_ssid` | Optional | Optional | Free Community API |
| `MEDIASTACK_API_KEY` | **Mediastack** | Public News Search | `domain`, `url`, `username` | Optional | Optional | Free Tier (500 req/mo) |
| `BEVIGIL_API_KEY` | **BeVigil** | Mobile App Endpoint Intel | `domain`, `url` | Optional | Optional | Free Tier / Public API |

---

## 🚀 Quickstart

### Option 1: Docker Compose (Recommended)

```bash
cd opentrace-local
cp .env.example .env
docker compose up --build
```
Access the application at `http://localhost:5173`.

---

### Option 2: Local Development

#### 1. Check System Dependencies
```bash
python3 tools/check_dependencies.py
```
To install missing OSINT binaries (ExifTool, Sherlock, Maigret):
```bash
bash tools/install_local_tools.sh
```

#### 2. Start Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

#### 3. Start Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## 🧪 Testing & Verification

Run the 100% offline, fully-mocked test suite:

```bash
cd backend
source .venv/bin/activate
PYTHONPATH=. pytest --tb=short -v
ruff check .
ruff format --check .
mypy app
```

---

## 📄 Legal & Privacy Policies

- [SECURITY.md](SECURITY.md): Subprocess isolation, SSRF defenses, secret redaction, and local host security.
- [PRIVACY.md](PRIVACY.md): Zero telemetry, data minimization, and anti-stalking rules.
- [LICENSE](LICENSE): Apache-2.0 License.

# API Keys & Credentials Inventory

## 1. Summary Overview

- **Total API Keys Declared in Config**: 3 (Gemini, VirusTotal, URLScan)
- **Currently Configured Keys in `.env`**: 1 (Gemini)
- **Unconfigured Keys**: 2 (VirusTotal, URLScan)
- **Zero-Key / Offline Tools**: 5 (ExifTool, Sherlock, Maigret, theHarvester, Wayback Machine)

---

## 2. LLM & AI Engine Keys

| Variable Name | Role / Purpose | Status | Pricing / Free Tier Note | Required for MVP? |
|---|---|---|---|---|
| **GEMINI_API_KEY** | Chat, Intent & Tool Routing | **Configured** | Free tier (15 RPM / 1M TPM) | Yes (For natural language chat) |
| **GEMINI_ROUTER_KEY** | Secondary Tool Routing (if split) | **Empty** | Free tier (15 RPM / 1M TPM) | Optional |
| **OPENAI_API_KEY** | Fallback LLM | **Empty** | Paid / Credit-based | Optional |
| **ANTHROPIC_API_KEY** | Fallback LLM | **Empty** | Paid / Credit-based | Optional |

---

## 3. OSINT API Providers (External Lookups)

| Provider Name | Env Variable Name | Category | Status in `.env` | Free Tier / Quota |
|---|---|---|---|---|
| **VirusTotal** | `VIRUSTOTAL_API_KEY` | URL/Domain/Hash | **Empty** | Free public API (4 req/min, 500/day) |
| **URLScan.io** | `URLSCAN_API_KEY` | URL Scanner | **Empty** | Free tier (5000 public scans/month) |
| **AbuseIPDB** | `ABUSEIPDB_API_KEY` | IP Reputation | **Empty** | Free tier (1000 checks/day) |
| **Numverify** | `NUMVERIFY_API_KEY` | Phone Validation | **Empty** | 250 requests free total |
| **Veriphone** | `VERIPHONE_API_KEY` | Phone Carrier | **Empty** | 1000 requests/month free |
| **Etherscan** | `ETHERSCAN_API_KEY` | Crypto (ETH) | **Empty** | Free tier (5 calls/sec) |
| **Picarta** | `PICARTA_API_KEY` | Image Geolocation | **Empty** | 100 requests/day free |
| **Bing Search** | `BING_WEB_SEARCH_API_KEY` | Web Search | **Empty** | 1000 transactions/month free |
| **Google Search** | `GOOGLE_CUSTOM_SEARCH_API_KEY` | Web Search | **Empty** | 100 queries/day free |
| **Have I Been Pwned** | `HIBP_API_KEY` | Breach Signal | **Empty** | Paid (~$3.50/mo subscription) |

*Note: All external lookup keys are optional. When unconfigured, providers display as `NOT_CONFIGURED` in the UI and steps are automatically bypassed in scan planning.*

---

## 4. Zero-Key Tools (Work 100% Free Without Any Key)

| Tool / Provider | Category | Execution Type | Status |
|---|---|---|---|
| **ExifTool** | Image Metadata & Hashes | Local Binary | Installed / Ready |
| **Sherlock** | Username Search (400+ sites) | Local Subprocess | Installed / Ready |
| **Maigret** | Username Profile Dossier | Local Subprocess | Installed / Ready |
| **theHarvester** | Public Email & Domain Intel | Local Passive | Installed / Ready |
| **Wayback Machine** | Archive & Snapshot Checks | Public API (No Key) | Ready |
| **IP-API** | Geolocation & ASN | Public API (No Key) | Ready |
| **BGPView** | Network & ASN Details | Public API (No Key) | Ready |
| **DomainsDB** | Registered Domain Search | Public API (No Key) | Ready |

---

## 5. Multi-Key Setup Feasibility (Gemini Split)

For large-scale investigations, rate limits on the free tier of the Gemini API (15 Requests Per Minute) can be bypassed by splitting roles between two distinct API keys:

1. **Configure `.env`**:
   Add secondary key names to the environment configuration:
   ```bash
   GEMINI_CHAT_KEY=AIzaSy...conversational_key
   GEMINI_ROUTER_KEY=AIzaSy...routing_key
   ```

2. **Register in `config.py`**:
   Declare these fields in the `Settings` class:
   ```python
   GEMINI_CHAT_KEY: str | None = None
   GEMINI_ROUTER_KEY: str | None = None
   ```

3. **Backend Routing Dispatcher**:
   - **Key 1 (`GEMINI_CHAT_KEY`)** is passed to the conversational endpoint in `process_chat_message()` for rendering chat replies and natural UI streaming.
   - **Key 2 (`GEMINI_ROUTER_KEY`)** is loaded exclusively by the intent classifier and tool decision engines (e.g. `detect_and_normalize_indicator()`) to identify indicators and build scan plans.
   
This configuration doubles the effective request quota and ensures conversational availability is unaffected by backend scans.

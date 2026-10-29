---
id: methodologies/attack-surface-core-selectors
title: "Attack Surface & Chaining Playbook: Core Selectors & Technical Infrastructure"
category: methodologies
clue_type: "email,phone,domain,ip,crypto_address,image,username,person"
review_date: "2026-10-04"
version: "1.0"
---

# Core Selectors & Technical Infrastructure Attack Surface Playbook

Source Attribution: Sinwindie OSINT Attack Surface Model covering Person, Websites, IP, Dark Web, Image Analysis, Cryptocurrency, Phone, Email, and Username.

---

## 1. Person Attack Surface
- **Identity & Demographics**: Full name, aliases, nicknames, maiden name, Date of Birth (DOB), Place of Birth, Citizenship, Gender identity.
- **IRL Attributes & Assets**:
  - Vehicles: Make, model, year, color, distinctive modifications or damage, License plate number, Vehicle Identification Number (VIN).
  - Physical Appearance: Hair color, eye color, height, glasses, tattoos, clothing brands, jewelry.
  - Medical conditions, smoking/drinking habits, fitness routines.
- **Geographic Pattern of Life**:
  - Home address, Workplace, Schools/Universities attended, Hang-out spots (gyms, bars, parks).
  - Direction of daily travel, commute routes, public transit lines.
- **Social Graph & Affiliations**:
  - Immediate family, spouse, children, classmates, coworkers, managers.
  - Club memberships, sports leagues, professional associations.
- **Digital Footprint Anchors**: Personal websites, blogs, gaming handles, registered domain names, email addresses, phone numbers.

---

## 2. General Website Attack Surface
- **Infrastructure & Ownership**:
  - Current & Historical WHOIS records (Registrant name, email, phone, physical address).
  - DNS Records: A, AAAA, MX, NS, TXT, SOA, SPF, DKIM, DMARC.
  - Related domains registered by the same entity (reverse WHOIS by email, phone, or name).
- **Source Code & Webpage Forensics**:
  - Analytics IDs: Google Analytics (`UA-`, `G-`), Google Tag Manager (`GTM-`), Google AdSense (`pub-`), Yandex Metrica IDs, Facebook Pixel IDs. Identifies other websites operated by the same owner.
  - HTML source code comments, author signatures, internal API endpoints.
  - Linked files: PDFs, Office documents (extract Author, Creator, LastModifiedBy metadata).
  - `robots.txt` and `sitemap.xml`: Hidden admin portals, staging directories, disallow directives.
- **Archival & Change Intelligence**:
  - Wayback Machine & Archive.today: Historical versions of "About Us", "Team", "Contact", and pricing pages prior to redaction.
  - Cached search engine pages and backlinks.

---

## 3. IP Address Attack Surface
- **Basic Network Attributes**:
  - IPv4 / IPv6 format, Static vs Dynamic allocation, Public vs Private IP.
  - Autonomous System Number (ASN), Netblock (CIDR), Internet Service Provider (ISP).
  - Physical geolocation (Country, Region, City, approximate coordinates).
- **Infrastructure Classification**:
  - Cloudflare / CDN proxy detection (uncover origin IP behind CDN).
  - VPN, commercial proxy, or datacenter IP check.
  - Tor Exit Node check (matches against public Tor directory consensus).
  - Hosted domains: Shared IP reverse DNS lookup.
- **Service & Banner Enumeration (Passive)**:
  - Shodan, Censys, GreyNoise: Open ports, running service banners (SSH, HTTP, FTP, RDP, VNC), SSL/TLS certificate serial numbers and SAN domains, Operating System fingerprint.
- **Reputation & Behavioral Intelligence**:
  - Spamhaus, abuseIPDB, malware C2 associations.
  - BitTorrent download history on IP ("I Know What You Download").

---

## 4. Dark Web Marketplace & Forum Attack Surface
- **Vendor Store Nodes**:
  - Vendor username, store description, join date, number of sales, buyer feedback/reviews.
  - Contact channels: PGP Public Key fingerprint, Tox ID, Jabber/XMPP with OTR, Wickr/Telegram handle.
  - Shipping origins and restrictions ("Ships from: Germany, Ships to: Worldwide excluding US").
- **Product & Listing Nodes**:
  - Product photos: Check image metadata, background surfaces, lighting, packaging materials.
  - Pricing, accepted cryptocurrencies (Bitcoin, Monero, USDT).
- **Infrastructure Fingerprints**:
  - `.onion` service URL, HTTP server response headers, server software, custom error pages.
  - Favicon hash (MurmurHash3): Search Shodan/Censys for matching clearweb servers exposing the same favicon.

---

## 5. Image & Forensic Analysis Attack Surface
- **Reverse Image Search Engines**:
  - Google Lens, Yandex Visual Search, Bing Images, TinEye, Baidu.
  - Transformations before searching: Crop to isolated faces, crop background objects, rotate, flip horizontally.
- **EXIF & File Metadata (ExifTool)**:
  - GPS Coordinates (Latitude, Longitude, Altitude).
  - Timestamps: DateTimeOriginal, CreateDate, ModifyDate.
  - Hardware info: Camera Make, Model, Lens model, Camera Serial Number.
  - Software info: Photoshop, Lightroom, iOS/Android version build.
  - File name conventions: `IMG_20240101_123456.jpg` (embedded timestamp), `WhatsApp Image...` (stripped metadata).
- **Visual Geolocation & Chronolocation**:
  - Architecture, vegetation/flora, road markings, license plate shapes, electrical outlet standards.
  - Shadow analysis (SunCalc): Calculate sun azimuth and elevation to verify time of day and year.
- **Forensic Integrity**:
  - Error Level Analysis (ELA), Noise consistency, Clone detection, Perceptual hashing (`pHash`, `dHash`, `aHash`).

---

## 6. Cryptocurrency & Blockchain Attack Surface
- **Wallet & Address Nodes**:
  - Native address validation (Bitcoin Base58/Bech32, Ethereum 0x, Solana Base58, Tron Base58).
  - ENS domains (`.eth`), Unstoppable domains (`.crypto`), Solana naming service (`.sol`).
  - Vanity wallet prefixes (custom-generated addresses).
- **Transaction Flow & Graph Nodes**:
  - Transaction hash, block height, confirmation timestamp, gas/miner fees.
  - Incoming vs Outgoing transaction flows: Cluster addresses using Common-Input Ownership Heuristic.
  - Counterparties: Centralized Exchange (CEX) deposit wallets (Binance, Coinbase, Kraken - high KYC pivot value).
  - Mixing & Tumbling services: Tornado Cash, ChipMixer, Wasabi CoinJoin transactions.
- **Smart Contract & NFT Footprints**:
  - Deployed smart contracts, minting transactions, ERC-20 / ERC-721 token transfers.

---

## 7. Telephone Number Attack Surface
- **Carrier & Line Type**:
  - E.164 normalization (+CountryCode AreaCode Number).
  - Line type identification: Mobile, Fixed-line (Landline), VoIP (burner, Google Voice, Skype, Twilio), Toll-free.
  - Mobile Network Operator (MNO), Mobile Country Code (MCC), Mobile Network Code (MNC), original vs ported carrier.
- **Geographic & Number Neighbor Analysis**:
  - Country, state, telecommunications circle/region.
  - Number Neighbor (+1 / -1 last digit): Often used by friends, family, or scam groups registered in batch.
- **App & Identity Registration (Passive / Legitimate API)**:
  - HLR Lookup: Real-time network reachability, roaming status, IMSI.
  - Messaging apps presence: WhatsApp profile picture and status, Telegram username, Signal registration.
  - Breached credential exposure: Phone number appearing in combolists or CRM customer leaks.

---

## 8. Email Address Attack Surface
- **Syntactic & Lexical Decomposition**:
  - Local part decomposition: First/last name fragments, birth years, graduation dates (`john.smith94@...` $\implies$ John Smith, born $\sim 1994$).
  - Domain type: Disposable/temporary mail, free webmail (Gmail, Yahoo, Outlook), corporate domain, custom domain.
- **Platform Registration Footprint (Zero-Interaction)**:
  - Account existence probes (Holehe 120+ platforms): Check whether email is registered on Spotify, Twitter, GitHub, Adobe, Amazon, Airbnb.
  - Gravatar MD5 hash: Query `gravatar.com/avatar/{md5_hash}` for public profile, real name, avatar photo, and linked URLs.
- **Mail Gateway & Infrastructure Hygiene**:
  - DNS MX records, SPF (`v=spf1`), DKIM, DMARC policies.
  - Corporate email format inference (e.g. `{first}.{last}@{domain}`).

---

## 9. Username Attack Surface
- **Lexical Pattern & Symbolism Analysis**:
  - Semantic breakdown: Words, leetspeak (`3` $\implies$ `e`, `0` $\implies$ `o`), phonetic spellings, favorite fandoms/gaming terms.
  - Embedded numeric suffixes: Birth years (`1992`), area codes (`212`), jersey numbers (`23`).
- **Cross-Platform Enumeration**:
  - Fast platform probing (Sherlock, WhatsMyName, Maigret): Scan 400+ social networks, forums, blogs, gaming networks.
  - Soft-404 rejection: Distinguish between genuine active profiles and generic fallback pages.
- **Search Engine Dorking & Archival Pivots**:
  - Dork patterns: `"{username}" -site:{primary_platform}` to discover obscure forum appearances, pastebins, code snippets.
  - PGP keyservers: Search keys.openpgp.org for public keys signed with this handle.

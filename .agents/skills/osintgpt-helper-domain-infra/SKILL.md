---
name: osintgpt-helper-domain-infra
description: >-
  Domain intelligence, WHOIS forensics, Certificate Transparency (crt.sh) subdomain enumeration,
  DNS record auditing, ASN/IP routing analysis, and cloud storage bucket reconnaissance for OsintGpt.
  Triggers on: 'domain osint', 'whois', 'subdomain enum', 'dns lookup', 'crt.sh', 'shodan',
  'ip recon', 'domain lookup', or when auditing domains and network infrastructure in OsintGpt.
domain: osint
composable: true
---

# osintgpt-helper-domain-infra

Domains anchor organizations, web portals, email servers, and cloud endpoints. This skill governs passive domain reconnaissance, TLS certificate enumeration, historical WHOIS tracking, and network topology mapping.

---

## 1. Domain Reconnaissance Stages

```mermaid
flowchart TD
    A["Target Domain (example.com)"] --> B["WHOIS Registration & Registrar Details"]
    A --> C["DNS Enumeration (A, AAAA, MX, TXT, NS, SOA)"]
    A --> D["Certificate Transparency: crt.sh Subdomain Discovery"]
    C & D --> E["IP Addresses & Autonomous System Number (ASN)"]
    E --> F["Reverse IP & Shared Hosting Correlation"]
    A --> G["Public Cloud Storage Bucket Probes (S3, GCP, Azure)"]
    B & C & D & E & F & G --> H["Network Infrastructure Map"]
```

---

## 2. Certificate Transparency Subdomain Enumeration

Every issued TLS certificate is logged in immutable public Certificate Transparency (CT) logs. Querying CT reveals live, staging, dev, and historical subdomains without sending a single packet to the target domain.

### Querying crt.sh Programmatically:
```python
import httpx

async def get_subdomains_from_crt(domain: str) -> set:
    url = f"https://crt.sh/?q=%.{domain}&output=json"
    subdomains = set()
    
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(url, timeout=15.0)
            if resp.status_code == 200:
                entries = resp.json()
                for entry in entries:
                    name_value = entry.get("name_value", "")
                    for sub in name_value.split("\n"):
                        sub = sub.strip().lower()
                        if not sub.startswith("*") and sub.endswith(domain):
                            subdomains.add(sub)
        except Exception as e:
            print("crt.sh query error:", e)
            
    return subdomains
```

---

## 3. Passive DNS & TXT Record Mining

DNS TXT records contain identity verifications and software integration fingerprints:
- `google-site-verification=...`
- `facebook-domain-verification=...`
- `apple-domain-verification=...`
- `docusign=...`
- `atlassian-domain-verification=...`

```bash
# Full DNS record dump
dig +nocmd example.com any +multiline +noall +answer
```

---

## 4. Reverse IP & ASN Geolocation

Given an IP resolved from the domain:
```bash
# Query ASN and BGP routing prefix
whois -h whois.radb.net <IP>

# Query AbuseIPDB / Shodan passive open telemetry
curl -s "https://internetdb.shodan.io/<IP>"
```

The Shodan InternetDB returns:
- Open TCP/UDP ports
- Hostnames
- CVEs associated with running software
- Tags (e.g., `vpn`, `cloud`, `tor`)

---

## 5. Cloud Bucket Discovery Patterns

Organizations frequently store assets, backups, and staging files on public cloud storage with predictable naming schemes:
- AWS S3: `http://{company}-{keyword}.s3.amazonaws.com`
- Google Cloud: `https://storage.googleapis.com/{company}-{keyword}`
- Azure Blob: `https://{company}{keyword}.blob.core.windows.net`

Keywords: `dev`, `staging`, `prod`, `backup`, `assets`, `data`, `internal`.

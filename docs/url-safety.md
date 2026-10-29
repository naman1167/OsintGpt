# URL Safety & Validation Framework

## 1. Scope & Defensive Objectives

FraudTrace provides client-side, defensive URL analysis to assist investigators with identifying suspicious link structures, misleading domains, and delivery mechanisms used in fraud and phishing scams.

### Guarantees:
- **SSRF Immunity**: Prohibits private networks (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), loopback (`127.0.0.0/8`, `::1`), link-local (`169.254.0.0/16`), multicast, and cloud instance metadata services (`169.254.169.254`, `metadata.google.internal`).
- **DNS-Rebinding Pre-Flight Check**: Resolves domain names to IP addresses prior to initiating any connection. If any resolved IP is internal, the request is immediately blocked.
- **Dangerous Scheme Rejection**: Rejects `file://`, `data:`, `javascript:`, `ftp://`, `ssh://`, and all non-HTTP protocols.
- **Embedded Credential Stripping**: Rejects URLs formatted as `http://user:password@host` to prevent credential leakage.

---

## 2. Local Heuristic Risk Indicators

Local heuristics execute 100% locally with zero external network requests.

| Rule Identifier | Severity | Trigger Condition |
|---|---|---|
| `insecure_transport_http` | Warning | Unencrypted `http://` protocol rather than `https://` |
| `ip_literal_host` | Warning | Host is a direct IP address rather than a domain name |
| `punycode_idn_domain` | Warning | Host contains internationalized Punycode (`xn--`) |
| `excessive_subdomain_depth` | Warning | Host contains >4 nested subdomain labels |
| `non_standard_port` | Warning | Port is not standard 80 or 443 |
| `excessive_url_length` | Info | Total URL string length >150 characters |
| `dense_percent_encoding` | Info | Repeated hex-encoded byte sequences in path or query |
| `brand_keyword_in_subdomain` | Suspicious | Known brand name (e.g. `paypal`, `google`) nested in third-party domain |
| `typosquatting_character_substitution` | Suspicious | Leetspeak or character substitution lookalikes (e.g. `0` for `o`, `1` for `l`) |

---

## 3. Disclaimers & Posture

> *"Local heuristics evaluate structural and formatting characteristics. They represent technical signals only and do not constitute a final verdict of maliciousness or legitimacy."*

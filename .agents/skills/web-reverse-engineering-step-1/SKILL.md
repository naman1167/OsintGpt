---
name: web-reverse-engineering-step-1
description: >-
  Step 1 of Web Application Reverse Engineering - Perimeter Reconnaissance, CDN/WAF Fingerprinting & Framework Identification.
  Probes edge infrastructure (Cloudflare, Akamai, CloudFront), security headers, Content Security Policy (CSP),
  WAF/bot mitigations (Turnstile, Datadome), framework delivery markers (Next.js, Nuxt, Remix, SPA vs SSR),
  and discovers surface routes via sitemap, robots, and build manifests.
domain: engineering
composable: true
---

# Web Reverse Engineering Step 1: Perimeter Reconnaissance, CDN/WAF Fingerprinting & Framework Identification

This skill performs initial perimeter probing, edge delivery analysis, security policy inspection, and client/server framework fingerprinting on a target web application before deeper bundle harvesting or dynamic instrumentation begins.

---

## 1. Objectives

1. **Edge & Infrastructure Fingerprinting**: Identify the hosting provider, reverse proxy, and CDN layer (Cloudflare, Akamai, Fastly, AWS CloudFront, Vercel Edge).
2. **WAF & Bot Mitigation Detection**: Detect anti-bot protections, CAPTCHA integrations, and challenge mechanisms (Cloudflare Turnstile, DataDome, PerimeterX / HUMAN, Kasada, AWS WAF).
3. **Delivery Architecture & Framework Detection**: Determine whether the application is Single-Page App (SPA), Server-Side Rendered (SSR), Static Site Generated (SSG), or Multi-Page App (MPA). Fingerprint frameworks (Next.js, Nuxt, SvelteKit, Remix, Gatsby, Angular, Vue, React, Laravel, Rails, Django).
4. **Surface Route & Endpoint Discovery**: Harvest metadata, sitemaps, robots rules, security files, and build manifests (`robots.txt`, `sitemap.xml`, `security.txt`, `.well-known/`, `_buildManifest.js`).
5. **Security & CSP Audit**: Deconstruct `Content-Security-Policy`, `Strict-Transport-Security`, `X-Frame-Options`, and CORS headers to identify trusted API domains, script CDNs, and websocket origins.

---

## 2. Directory Initialization

Ensure the step output directory exists:

```bash
TARGET_URL="${1:-https://example.com}"
DOMAIN=$(echo "$TARGET_URL" | sed -e 's|^[^/]*//||' -e 's|[/:]|_|g')
OUT_DIR="./reverse_out/${DOMAIN}/recon"
mkdir -p "$OUT_DIR"
```

---

## 3. Step-by-Step Procedure

### 3.1 HTTP Header & Edge Infrastructure Extraction
Perform an initial probe to extract raw response headers:

```bash
curl -sIL -A "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36" \
  "$TARGET_URL" > "$OUT_DIR/headers_raw.txt"

# Extract key infrastructure headers
grep -Ei '^(server|via|x-powered-by|cf-ray|cf-cache-status|x-amz-cf-id|x-cache|x-vercel-id|x-render-origin-server|fastly-debug-digest|akamai):' \
  "$OUT_DIR/headers_raw.txt" | sort -u > "$OUT_DIR/edge_infrastructure.txt"
```

Common CDN Indicators:
- `CF-Ray`, `cf-cache-status` -> Cloudflare
- `x-amz-cf-id`, `X-Amz-Cf-Pop` -> AWS CloudFront
- `X-Vercel-Id`, `x-vercel-cache` -> Vercel Edge Network
- `X-Served-By`, `Fastly-Debug-Digest` -> Fastly
- `X-Akamai-Transformed`, `akamai-grn` -> Akamai Edge

---

### 3.2 WAF & Bot Mitigation Fingerprinting
Examine headers, cookies, and initial HTML scripts for anti-bot signatures:

```bash
# Check cookies for bot mitigation tokens
curl -s -c "$OUT_DIR/cookies.txt" "$TARGET_URL" > /dev/null
grep -Ei '(__cf_bm|cf_clearance|_px3|_pxhd|datadome|kpsdk|bm_sz|_abck)' "$OUT_DIR/cookies.txt" > "$OUT_DIR/bot_cookies.txt"

# Check HTML for Turnstile / reCAPTCHA / Datadome tags
curl -sL "$TARGET_URL" | grep -Ei \
  '(challenges.cloudflare.com/turnstile|google.com/recaptcha|hcaptcha.com/1/api.js|datadome.js|perimeterx|kasada)' \
  > "$OUT_DIR/bot_scripts.txt"
```

---

### 3.3 Delivery Architecture & Framework Fingerprinting
Fetch the root HTML page and inspect framework-specific hydration state tags:

```bash
curl -sL -A "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko)" \
  "$TARGET_URL" > "$OUT_DIR/index.html"
```

Run framework signature matching:

```python
# $OUT_DIR/fingerprint_framework.py
import re, json

with open("$OUT_DIR/index.html", "r", encoding="utf-8", errors="ignore") as f:
    html = f.read()

frameworks = {}

# Next.js
if "__NEXT_DATA__" in html:
    match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.DOTALL)
    frameworks["Next.js"] = {
        "ssr": True,
        "build_id": json.loads(match.group(1)).get("buildId") if match else None,
        "page": json.loads(match.group(1)).get("page") if match else None
    }
elif "_next/static" in html:
    frameworks["Next.js"] = {"ssr": False, "static": True}

# Nuxt.js
if "__NUXT__" in html or "_nuxt/" in html:
    frameworks["Nuxt.js"] = {"present": True}

# Remix
if "__remixContext" in html:
    frameworks["Remix"] = {"present": True}

# Svelte / SvelteKit
if "__sveltekit" in html or re.search(r'svelte-[a-z0-9]+', html):
    frameworks["SvelteKit"] = {"present": True}

# React SPA (Standard)
if 'id="root"' in html or 'id="app"' in html:
    if re.search(r'static/js/main\.[a-z0-9]+\.js', html):
        frameworks["React_CRA"] = {"present": True}
    elif 'type="module"' in html and 'src="/src/' in html:
        frameworks["Vite"] = {"present": True}

# Angular
if 'ng-version' in html or re.search(r'runtime\.[a-z0-9]+\.js', html):
    frameworks["Angular"] = {"present": True}

# Backend templates
if 'wp-content' in html:
    frameworks["WordPress"] = {"present": True}
if 'csrfmiddlewaretoken' in html:
    frameworks["Django"] = {"present": True}
if 'XSRF-TOKEN' in html or '_token' in html:
    frameworks["Laravel"] = {"present": True}

with open("$OUT_DIR/framework_profile.json", "w") as out:
    json.dump(frameworks, out, indent=2)
print("Framework profile generated:", json.dumps(frameworks, indent=2))
```

---

### 3.4 Surface Route & Endpoint Discovery
Probe standard discovery files:

```bash
for endpoint in robots.txt sitemap.xml sitemap_index.xml .well-known/security.txt; do
  STATUS=$(curl -s -o "$OUT_DIR/$(basename $endpoint)" -w "%{http_code}" "$TARGET_URL/$endpoint")
  echo "GET /$endpoint -> HTTP $STATUS"
done

# If Next.js was detected, probe build manifests
if grep -q "Next.js" "$OUT_DIR/framework_profile.json" 2>/dev/null; then
  BUILD_ID=$(python3 -c "import json; data=json.load(open('$OUT_DIR/framework_profile.json')); print(data.get('Next.js',{}).get('build_id') or '')")
  if [ -n "$BUILD_ID" ]; then
    echo "Harvesting Next.js build manifests for BuildId: $BUILD_ID"
    curl -sL "$TARGET_URL/_next/static/$BUILD_ID/_buildManifest.js" > "$OUT_DIR/_buildManifest.js"
    curl -sL "$TARGET_URL/_next/static/$BUILD_ID/_ssgManifest.js" > "$OUT_DIR/_ssgManifest.js"
  fi
fi
```

---

### 3.5 Content Security Policy (CSP) Deconstruction
Extract the `Content-Security-Policy` header to map external services and backend APIs:

```bash
CSP=$(grep -i '^content-security-policy:' "$OUT_DIR/headers_raw.txt" | head -n 1 | cut -d: -f2-)

if [ -n "$CSP" ]; then
  python3 -c "
import json, re

csp_str = '''$CSP'''
directives = {}
for part in csp_str.split(';'):
    part = part.strip()
    if not part: continue
    tokens = part.split()
    directive = tokens[0]
    sources = tokens[1:]
    directives[directive] = sources

with open('$OUT_DIR/csp_analysis.json', 'w') as f:
    json.dump(directives, f, indent=2)

print('Discovered API/Connect domains in CSP:')
for s in directives.get('connect-src', []):
    print('  - ' + s)
"
fi
```

---

## 4. Deliverables Checklist

- [ ] `$OUT_DIR/headers_raw.txt` — Full raw HTTP header response.
- [ ] `$OUT_DIR/edge_infrastructure.txt` — Identified CDN, edge proxies, and server headers.
- [ ] `$OUT_DIR/framework_profile.json` — Identified client/server framework, rendering paradigm, and build metadata.
- [ ] `$OUT_DIR/csp_analysis.json` — Parsed Content-Security-Policy directives revealing API backends and connect origins.
- [ ] `$OUT_DIR/robots.txt` & `$OUT_DIR/sitemap.xml` — Surface sitemap and crawler policies.

---

## 5. Hand-off to Step 2
Once perimeter profiling is complete:
1. Provide the detected framework and base asset URLs to **`web-reverse-engineering-step-2`**.
2. If Next.js `_buildManifest.js` or Nuxt manifest was extracted, forward it for automated chunk tree crawling.

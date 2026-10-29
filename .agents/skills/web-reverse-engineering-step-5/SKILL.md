---
name: web-reverse-engineering-step-5
description: >-
  Step 5 of Web Application Reverse Engineering - Client Storage, Cache, Service Workers & Auth Lifecycle.
  Audits LocalStorage, SessionStorage, IndexedDB schemas, Service Worker offline caching policies (Workbox),
  reverse engineers token/session lifecycles (JWT, OAuth/PKCE), and analyzes client-side anti-bot telemetry scripts.
domain: engineering
composable: true
---

# Web Reverse Engineering Step 5: Client Storage, Cache, Service Workers & Auth Lifecycle

This skill analyzes persistent client-side data mechanisms, Service Worker caching layers, authentication and session renewal lifecycles, and device fingerprinting or anti-bot telemetry routines.

---

## 1. Objectives

1. **Client Storage Auditing**: Map all keys and data schemas used in `localStorage`, `sessionStorage`, `IndexedDB`, and `document.cookie`.
2. **Service Worker & Offline Cache Inspection**: Deconstruct Service Worker scripts (`sw.js`), Workbox precache manifests, and runtime caching strategies (`CacheFirst`, `NetworkFirst`, `StaleWhileRevalidate`).
3. **Authentication & Session Lifecycle Deconstruction**:
   - Trace token storage architecture (In-Memory closure vs LocalStorage vs HttpOnly cookie).
   - Reverse engineer token refresh routines (HTTP 401 interceptors, silent iframe refresh, token rotation timers).
   - Map OAuth2 / OpenID Connect / PKCE implementations (`code_verifier`, `code_challenge`, state parameters).
4. **Telemetry & Anti-Bot Script Analysis**: Identify client-side device fingerprinting (Canvas, WebGL vendor, AudioContext, battery status, WebRTC IP probing).

---

## 2. Directory Initialization

```bash
TARGET_URL="${1:-https://example.com}"
DOMAIN=$(echo "$TARGET_URL" | sed -e 's|^[^/]*//||' -e 's|[/:]|_|g')
OUT_DIR="./reverse_out/${DOMAIN}/storage"
mkdir -p "$OUT_DIR"/workers "$OUT_DIR"/auth
```

---

## 3. Step-by-Step Procedure

### 3.1 Client Storage Forensic Audit
Scan extracted client code for persistent storage operations:

```python
# $OUT_DIR/audit_storage_keys.py
import os, re, json

sources_dir = "./reverse_out/${DOMAIN}/sources"
storage_keys = {
    "localStorage": set(),
    "sessionStorage": set(),
    "indexedDB": set(),
    "cookies": set()
}

ls_pattern = re.compile(r'localStorage\.(?:getItem|setItem|removeItem)\(["\']([a-zA-Z0-9_\-\.:]+)["\']')
ss_pattern = re.compile(r'sessionStorage\.(?:getItem|setItem|removeItem)\(["\']([a-zA-Z0-9_\-\.:]+)["\']')
idb_pattern = re.compile(r'(?:indexedDB\.open|new\s+Dexie)\(["\']([a-zA-Z0-9_\-\.:]+)["\']')
cookie_pattern = re.compile(r'(?:getCookie|setCookie|Cookies\.(?:get|set))\(\s*["\']([a-zA-Z0-9_\-\.:]+)["\']')

for root, _, files in os.walk(sources_dir):
    for f in files:
        if not f.endswith(".js"): continue
        with open(os.path.join(root, f), "r", encoding="utf-8", errors="ignore") as stream:
            content = stream.read()
            for m in ls_pattern.findall(content): storage_keys["localStorage"].add(m)
            for m in ss_pattern.findall(content): storage_keys["sessionStorage"].add(m)
            for m in idb_pattern.findall(content): storage_keys["indexedDB"].add(m)
            for m in cookie_pattern.findall(content): storage_keys["cookies"].add(m)

out_data = {k: sorted(list(v)) for k, v in storage_keys.items()}
with open("$OUT_DIR/storage_keys_inventory.json", "w") as out:
    json.dump(out_data, out, indent=2)

print("Discovered Storage Keys:", json.dumps(out_data, indent=2))
```

Run audit:
```bash
python3 "$OUT_DIR/audit_storage_keys.py"
```

---

### 3.2 Service Worker & CacheStorage Analysis
Probe and harvest the Service Worker script:

```bash
# Probe common Service Worker locations
for sw_path in sw.js service-worker.js worker.js workbox-sw.js; do
  STATUS=$(curl -s -o "$OUT_DIR/workers/$sw_path" -w "%{http_code}" "$TARGET_URL/$sw_path")
  if [ "$STATUS" -eq 200 ]; then
    echo "[FOUND] Service Worker at: /$sw_path"
  else
    rm -f "$OUT_DIR/workers/$sw_path"
  fi
done

# Analyze Service Worker caching strategy
if ls "$OUT_DIR/workers/"*.js 1> /dev/null 2>&1; then
  python3 -c "
import glob, re

for f in glob.glob('$OUT_DIR/workers/*.js'):
    with open(f) as stream:
        code = stream.read()
    print('--- Analysis for ' + f + ' ---')
    strategies = re.findall(r'(CacheFirst|NetworkFirst|StaleWhileRevalidate|NetworkOnly|CacheOnly)', code)
    print('Caching Strategies:', set(strategies))
    precache = re.findall(r'url\s*:\s*[\"\']([^\"\']+)[\"\']', code)
    print(f'Precached assets count: {len(precache)}')
" > "$OUT_DIR/workers/sw_analysis.txt"
fi
```

---

### 3.3 Authentication & Session Lifecycle Deconstruction

#### A. Token Interceptor & Refresh Flow
Locate HTTP interceptor routines handling 401 Unauthorized responses and refresh tokens:

```bash
grep -rnE '(axios\.interceptors\.response\.use|_retry|refreshToken|refresh_token)' \
  "./reverse_out/${DOMAIN}/sources" -A 10 > "$OUT_DIR/auth/refresh_token_logic.txt"
```

#### B. PKCE & OAuth Flow Detection
Search for OAuth2 PKCE parameter generation:

```bash
grep -rnE '(code_challenge|code_verifier|crypto\.subtle\.digest|SHA-256)' \
  "./reverse_out/${DOMAIN}/sources" > "$OUT_DIR/auth/pkce_flow.txt"
```

#### C. Synthesize Authentication State Diagram
Create a Mermaid diagram representing the client authentication flow:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant App as Client SPA
    participant Storage as LocalStorage / Cookie
    participant AuthAPI as Auth Service
    participant ResourceAPI as Resource API

    User->>App: Submits Credentials
    App->>AuthAPI: POST /api/auth/login
    AuthAPI-->>App: { access_token, refresh_token, user_profile }
    App->>Storage: Persist refresh_token / session
    App->>ResourceAPI: GET /api/v1/user (Header: Bearer access_token)
    ResourceAPI-->>App: 401 Unauthorized (Token Expired)
    App->>AuthAPI: POST /api/auth/refresh { refresh_token }
    AuthAPI-->>App: { access_token: new_token }
    App->>ResourceAPI: Replay GET /api/v1/user (Header: Bearer new_token)
    ResourceAPI-->>App: 200 OK
```

Save the rendered diagram to `$OUT_DIR/auth/auth_lifecycle.mermaid`.

---

### 3.4 Telemetry, Fingerprinting & Anti-Bot Inspection
Search client bundles for browser hardware inspection routines:

```python
# $OUT_DIR/audit_telemetry.py
import os, re, json

sources_dir = "./reverse_out/${DOMAIN}/sources"
telemetry_indicators = {
    "canvas_fingerprint": r'toDataURL\(|getImageData\(|isPointInPath\(',
    "webgl_fingerprint": r'getParameter\(37445\)|getParameter\(37446\)|UNMASKED_RENDERER_WEBGL',
    "audio_fingerprint": r'createOscillator|createDynamicsCompressor|OfflineAudioContext',
    "webrtc_ip_leak": r'RTCPeerConnection|createDataChannel|createOffer',
    "screen_battery": r'navigator\.getBattery|screen\.colorDepth|screen\.pixelDepth'
}

findings = {}

for root, _, files in os.walk(sources_dir):
    for f in files:
        if not f.endswith(".js"): continue
        with open(os.path.join(root, f), "r", encoding="utf-8", errors="ignore") as stream:
            content = stream.read()
            for check, pattern in telemetry_indicators.items():
                if re.search(pattern, content):
                    findings.setdefault(check, []).append(os.path.join(root, f))

with open("$OUT_DIR/telemetry_analysis.json", "w") as out:
    json.dump({k: len(v) for k, v in findings.items()}, out, indent=2)

print("Telemetry & Fingerprinting Summary:", json.dumps({k: len(v) for k, v in findings.items()}, indent=2))
```

Run telemetry scanner:
```bash
python3 "$OUT_DIR/audit_telemetry.py"
```

---

## 4. Deliverables Checklist

- [ ] `$OUT_DIR/storage_keys_inventory.json` — Catalog of keys stored in LocalStorage, SessionStorage, and Cookies.
- [ ] `$OUT_DIR/workers/` — Harvested Service Worker scripts and Workbox cache strategies.
- [ ] `$OUT_DIR/auth/refresh_token_logic.txt` — Deconstructed token refresh and interceptor code.
- [ ] `$OUT_DIR/auth/auth_lifecycle.mermaid` — Reconstructed authentication sequence diagram.
- [ ] `$OUT_DIR/telemetry_analysis.json` — Fingerprinting and telemetry surface analysis.

---

## 5. Hand-off to Step 6
Proceed to **`web-reverse-engineering-step-6`** to validate token flows and dynamic storage state in a live, automated browser environment.

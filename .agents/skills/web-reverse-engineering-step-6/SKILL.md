---
name: web-reverse-engineering-step-6
description: >-
  Step 6 of Web Application Reverse Engineering - Dynamic Interception, Runtime Hooking & Monkey-Patching.
  Deploys automated headless browsers (Playwright/CDP) with pre-injection scripts to hook window.fetch,
  XMLHttpRequest, WebSocket frames, and WebCrypto subtle encryption, capturing live traffic, decrypted payloads,
  dynamic tokens, and recording HAR archives.
domain: engineering
composable: true
---

# Web Reverse Engineering Step 6: Dynamic Interception, Runtime Hooking & Monkey-Patching

This skill moves beyond static analysis to observe the web application executing in real-time. By injecting instrumentation shims via the Chrome DevTools Protocol (CDP) before page scripts execute, it captures runtime network traffic, dynamic HMAC signatures, WebCrypto key exchanges, and unmasked API payloads.

---

## 1. Objectives

1. **Automated Headless Instrumentation**: Launch an automated Chromium browser instance via Playwright with CDP hooks enabled.
2. **Network Layer Monkey-Patching**:
   - Hook `window.fetch` and `XMLHttpRequest` to capture request and response payloads, dynamic headers, and calculated timestamps/signatures.
   - Monkey-patch `WebSocket` to log all bidirectional frame traffic.
3. **Cryptographic Runtime Hooking**: Intercept `crypto.subtle` APIs (`encrypt`, `decrypt`, `sign`, `importKey`) to extract keys, initialization vectors (IVs), and plaintexts before encryption.
4. **HAR Recording**: Capture complete network sessions into an industry-standard HTTP Archive (`.har`) file.
5. **Interactive UI Triggering**: Automatically simulate clicks, scrolls, and navigations to load lazy chunks and trigger hidden API calls.

---

## 2. Directory Initialization

```bash
TARGET_URL="${1:-https://example.com}"
DOMAIN=$(echo "$TARGET_URL" | sed -e 's|^[^/]*//||' -e 's|[/:]|_|g')
OUT_DIR="./reverse_out/${DOMAIN}/traffic"
mkdir -p "$OUT_DIR"/hooks "$OUT_DIR"/replays
```

---

## 3. Step-by-Step Procedure

### 3.1 Pre-Execution Hook Script Authoring
Create a JavaScript injection payload that runs before any client code executes (`addInitScript` / `Page.addScriptToEvaluateOnNewDocument`):

```javascript
// $OUT_DIR/hooks/runtime_shims.js
(function() {
    window.__REVERSE_LOGS__ = {
        fetch: [],
        xhr: [],
        websocket: [],
        crypto: []
    };

    // 1. Hook Fetch
    const originalFetch = window.fetch;
    window.fetch = async function(...args) {
        const url = typeof args[0] === 'string' ? args[0] : (args[0] ? args[0].url : 'unknown');
        const options = args[1] || {};
        const logEntry = {
            timestamp: new Date().toISOString(),
            method: options.method || 'GET',
            url: url,
            headers: options.headers || {},
            body: options.body || null
        };
        try {
            const response = await originalFetch.apply(this, args);
            const clone = response.clone();
            clone.text().then(text => {
                logEntry.status = response.status;
                try { logEntry.responseBody = JSON.parse(text); }
                catch(e) { logEntry.responseBody = text.slice(0, 500); }
                window.__REVERSE_LOGS__.fetch.push(logEntry);
            });
            return response;
        } catch(err) {
            logEntry.error = err.message;
            window.__REVERSE_LOGS__.fetch.push(logEntry);
            throw err;
        }
    };

    // 2. Hook WebSocket
    const OriginalWebSocket = window.WebSocket;
    window.WebSocket = function(url, protocols) {
        const ws = new OriginalWebSocket(url, protocols);
        const originalSend = ws.send;
        ws.send = function(data) {
            window.__REVERSE_LOGS__.websocket.push({
                direction: 'OUTGOING',
                timestamp: new Date().toISOString(),
                data: data
            });
            return originalSend.apply(this, arguments);
        };
        ws.addEventListener('message', function(event) {
            window.__REVERSE_LOGS__.websocket.push({
                direction: 'INCOMING',
                timestamp: new Date().toISOString(),
                data: event.data
            });
        });
        return ws;
    };

    // 3. Hook WebCrypto Subtle
    if (window.crypto && window.crypto.subtle) {
        const subtle = window.crypto.subtle;
        const origEncrypt = subtle.encrypt;
        subtle.encrypt = async function(algo, key, data) {
            window.__REVERSE_LOGS__.crypto.push({
                op: 'encrypt',
                algo: algo,
                dataLength: data.byteLength,
                timestamp: new Date().toISOString()
            });
            return origEncrypt.apply(this, arguments);
        };
    }
})();
```

---

### 3.2 Dynamic Playwright Instrumentation Harness
Run the automated session using Playwright:

```python
# $OUT_DIR/run_interception.py
import asyncio, json, os
from playwright.async_api import async_playwright

target_url = "$TARGET_URL"
out_dir = "$OUT_DIR"

async def run():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            record_har_path=f"{out_dir}/session.har",
            record_har_url_filter="**/*",
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        )
        
        # Inject hooks before any script loads
        with open(f"{out_dir}/hooks/runtime_shims.js", "r") as f:
            shim_code = f.read()
        await context.add_init_script(shim_code)
        
        page = await context.new_page()
        print(f"Navigating to {target_url}...")
        try:
            await page.goto(target_url, wait_until="networkidle", timeout=30000)
        except Exception as e:
            print(f"Navigation completed with notice: {e}")
            
        # Simulate gentle scrolling to trigger lazy images and API calls
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2)")
        await asyncio.sleep(2)
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(2)
        
        # Extract runtime logs collected by shims
        logs = await page.evaluate("window.__REVERSE_LOGS__")
        with open(f"{out_dir}/captured_runtime_logs.json", "w") as out:
            json.dump(logs, out, indent=2)
            
        print(f"Captured {len(logs.get('fetch', []))} Fetch calls, {len(logs.get('websocket', []))} WS frames, {len(logs.get('crypto', []))} Crypto ops.")
        
        # Take a screenshot for visual context
        await page.screenshot(path=f"{out_dir}/rendered_page.png", full_page=True)
        await context.close()
        await browser.close()

asyncio.run(run())
```

Execute dynamic harness:
```bash
python3 "$OUT_DIR/run_interception.py"
```

---

### 3.3 HAR Traffic Analysis & Parameter Extraction
Extract unique request paths, status codes, and payloads from the captured `.har`:

```python
# $OUT_DIR/analyze_har.py
import json

with open("$OUT_DIR/session.har", "r") as f:
    har = json.load(f)

entries = har.get("log", {}).get("entries", [])
summary = []

for e in entries:
    req = e.get("request", {})
    res = e.get("response", {})
    summary.append({
        "method": req.get("method"),
        "url": req.get("url"),
        "status": res.get("status"),
        "content_type": res.get("content", {}).get("mimeType"),
        "time_ms": e.get("time")
    })

with open("$OUT_DIR/traffic_summary.json", "w") as out:
    json.dump(summary, out, indent=2)

print(f"Processed {len(summary)} HTTP requests from HAR.")
```

Run analyzer:
```bash
python3 "$OUT_DIR/analyze_har.py"
```

---

## 4. Deliverables Checklist

- [ ] `$OUT_DIR/session.har` — Full HTTP Archive containing real browser network traffic.
- [ ] `$OUT_DIR/captured_runtime_logs.json` — Deep logs from monkey-patched `fetch`, `WebSocket`, and `crypto.subtle`.
- [ ] `$OUT_DIR/traffic_summary.json` — Compact listing of all invoked endpoints and status codes.
- [ ] `$OUT_DIR/rendered_page.png` — Screenshot confirming visual state and successful rendering.

---

## 5. Hand-off to Step 7
With live network observations, decrypted payloads, and runtime telemetry captured:
1. Provide the captured parameters and request bodies to **`web-reverse-engineering-step-7`** for business logic deconstruction.
2. Cross-reference statically discovered endpoints (Step 4) with observed traffic (Step 6) to identify unexercised administrative or conditional routes.

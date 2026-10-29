---
name: web-reverse-engineering-master
description: >-
  Master Orchestrator for Web Application Reverse Engineering & Deep Architecture Analysis.
  Accepts a target website or web app URL, assesses technology stack, validates local toolchains,
  and sequentially coordinates Step 1 through Step 8 pipelines to deliver reconstructed source trees,
  API schemas (OpenAPI/GraphQL), state/auth lifecycle maps, and comprehensive Architecture Dossiers.
  Triggers on: 'web reverse engineering', 'reverse engineer website', 'reverse engineer web app',
  'analyze website architecture', 'web reversing', 'dissect web app', 'web-reverse-engineering-master'.
domain: engineering
composable: true
---

# Web Reverse Engineering — Master Orchestrator

This skill serves as the central command and controller for end-to-end Web Application Reverse Engineering. It provides an automated, gated, and deterministic workflow whenever a website or web application URL is provided for deep architectural and technical analysis.

---

## 1. Core Directives

1. **Gated Execution Discipline**: Never jump straight into bundle deobfuscation or traffic sniffing without passing:
   - **Gate 1**: Target Scope & URL Intake.
   - **Gate 2**: Local Toolchain & Environment Verification.
   - **Gate 3**: Perimeter Reconnaissance & Framework Identification.
2. **Layer Separation**: Distinguish cleanly between:
   - **Edge / Infrastructure Layer**: CDN, WAF, Reverse Proxies (Cloudflare, Akamai, CloudFront).
   - **Server / Delivery Layer**: SSR/SSG runtime (Next.js Node/Edge, Nuxt, Django, Rails, Laravel).
   - **Client Runtime Layer**: Bundles, AST, State stores (Zustand, Redux), DOM/Virtual DOM.
   - **Transport / API Layer**: REST endpoints, GraphQL queries, WebSocket duplex frames, SSE event streams.
   - **Storage & State Layer**: LocalStorage, IndexedDB, Service Workers, CacheStorage.
3. **Artifact Directory Structure**:
   All outputs for a target must be saved systematically in:
   ```bash
   OUT_DIR="./reverse_out/$(echo "$TARGET_URL" | sed -e 's|^[^/]*//||' -e 's|[/:]|_|g')"
   mkdir -p "$OUT_DIR"/{recon,assets,sources,api,storage,traffic,dossier}
   ```

---

## 2. Toolchain Verification (Gate 2)

Before starting the pipeline, verify that the required analysis utilities are installed:

| Tool | Purpose | Verification / Installation |
|---|---|---|
| `curl` / `openssl` | Perimeter probing & TLS handshake inspection | Built-in / System |
| `node` & `npx` | JS runtime & npm-based reversing tools | `node -v` (>= 18) |
| `python3` | Custom scripts & AST analyzers | `python3 --version` (>= 3.10) |
| `webcrack` | JS bundle deobfuscator & unpacker | `npx webcrack --version` |
| `source-map-explorer` | Source map analysis & bundle visualization | `npx source-map-explorer --version` |
| `playwright` (optional) | Dynamic headless browser & traffic interception | `pip install playwright && playwright install chromium` |

---

## 3. The 8-Step Modular Execution Pipeline

```mermaid
flowchart TD
    URL["Target Web App URL\n(https://example.com)"] --> S1["Step 1: Recon & Tech Stack\n(web-reverse-engineering-step-1)"]
    S1 --> S2["Step 2: Asset Discovery & Source Maps\n(web-reverse-engineering-step-2)"]
    S2 --> S3["Step 3: Client Deobfuscation & State\n(web-reverse-engineering-step-3)"]
    S3 --> S4["Step 4: API Surface & Stream Extraction\n(web-reverse-engineering-step-4)"]
    S4 --> S5["Step 5: Client Storage & Auth Lifecycle\n(web-reverse-engineering-step-5)"]
    S5 --> S6["Step 6: Dynamic Interception & Hooking\n(web-reverse-engineering-step-6)"]
    S6 --> S7["Step 7: Business Logic & Server Boundary\n(web-reverse-engineering-step-7)"]
    S7 --> S8["Step 8: Architecture Dossier & Mock Sandbox\n(web-reverse-engineering-step-8)"]

    S8 --> Complete["Deliverables:\n- Reconstructed Source Tree (src/)\n- OpenAPI / GraphQL Contract Specs\n- System Design & Sequence Diagrams\n- Comprehensive Architecture Dossier"]
```

---

## 4. Pipeline Coordination Matrix

| Step | Dedicated Skill Name | Primary Deliverable | Output Subdir |
|---|---|---|---|
| **Step 1** | `web-reverse-engineering-step-1` | Perimeter profile, WAF/CDN flags, framework identity, security headers | `$OUT_DIR/recon/` |
| **Step 2** | `web-reverse-engineering-step-2` | Harvested JS chunks, recovered source maps, reconstructed source tree | `$OUT_DIR/assets/`, `$OUT_DIR/sources/` |
| **Step 3** | `web-reverse-engineering-step-3` | De-minified modules, state store schemas (Redux/Zustand), component tree | `$OUT_DIR/sources/decompiled/` |
| **Step 4** | `web-reverse-engineering-step-4` | OpenAPI 3.0 spec, GraphQL schema, WebSocket protocols, SSE event streams | `$OUT_DIR/api/` |
| **Step 5** | `web-reverse-engineering-step-5` | LocalStorage/IndexedDB schemas, Service Worker caches, OAuth/auth flows | `$OUT_DIR/storage/` |
| **Step 6** | `web-reverse-engineering-step-6` | Intercepted runtime traffic, hooked function logs, crypto keys & nonces | `$OUT_DIR/traffic/` |
| **Step 7** | `web-reverse-engineering-step-7` | Deconstructed algorithms, client-side pricing/validation logic, boundary audit | `$OUT_DIR/dossier/logic_audit.md` |
| **Step 8** | `web-reverse-engineering-step-8` | Publication-grade Architecture Dossier, Mermaid blueprints, Local Mock Sandbox | `$OUT_DIR/dossier/ARCHITECTURE_DOSSIER.md` |

---

## 5. Execution Workflow

When the user specifies a website (e.g. `https://example.com`):
1. **Initialize Workspace**: Define `$TARGET_URL` and initialize `$OUT_DIR`.
2. **Execute Step 1**: Probe HTTP headers, WAF, framework markers, sitemaps, and robots.
3. **Execute Step 2**: Crawl all script tags and chunk manifests; probe for `.map` files; unpack source trees if found.
4. **Execute Step 3**: If source maps are missing, run AST deobfuscation (`webcrack`) and extract state architectures.
5. **Execute Step 4**: Catalog all internal REST, GraphQL, WebSocket, and SSE endpoints.
6. **Execute Step 5**: Inspect storage mechanisms, token management, and anti-bot challenge scripts.
7. **Execute Step 6**: Perform dynamic traffic interception and runtime monkey-patching if interactive exploration is needed.
8. **Execute Step 7**: Reverse engineer proprietary calculations, validation routines, and server trust boundaries.
9. **Execute Step 8**: Compile the final **Web Architecture & Reverse Engineering Intelligence Dossier** and generate runnable local API mocks.

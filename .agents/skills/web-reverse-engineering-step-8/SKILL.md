---
name: web-reverse-engineering-step-8
description: >-
  Step 8 of Web Application Reverse Engineering - Architecture Dossier, System Design Blueprint & Mock Sandbox.
  Consolidates findings from Steps 1-7 into a publication-grade Web Architecture Intelligence Dossier with Mermaid
  system diagrams, and scaffolds a runnable local mock server (Prism/MSW/Express) to simulate the target website offline.
domain: engineering
composable: true
---

# Web Reverse Engineering Step 8: Architecture Dossier, System Design Blueprint & Mock Sandbox

This skill synthesizes all findings, recovered source code, extracted schemas, and runtime captures from Steps 1 through 7 into a publication-grade **Web Architecture & Reverse Engineering Intelligence Dossier**. It also scaffolds an offline **Mock Sandbox**, allowing engineers to run simulated local instances of the reverse-engineered services.

---

## 1. Objectives

1. **Executive Synthesis & Technology Matrix**: Aggregate the target's complete technology stack into a unified reference matrix (Hosting, CDN, WAF, Framework, State, API Paradigm, Auth).
2. **Architectural Blueprints**: Generate high-fidelity Mermaid diagrams illustrating the client-server architecture, state flow, and authentication handshake.
3. **Publication-Grade Dossier Compilation**: Assemble a comprehensive, self-contained Markdown report (`ARCHITECTURE_DOSSIER.md`).
4. **Runnable Local Mock Sandbox**: Scaffold a ready-to-run Node/Express or Prism mock server based on the extracted OpenAPI 3.0 specification so that the frontend or API integrations can be emulated locally offline.

---

## 2. Directory Initialization

```bash
TARGET_URL="${1:-https://example.com}"
DOMAIN=$(echo "$TARGET_URL" | sed -e 's|^[^/]*//||' -e 's|[/:]|_|g')
OUT_DIR="./reverse_out/${DOMAIN}"
mkdir -p "$OUT_DIR"/dossier "$OUT_DIR"/mock_sandbox
```

---

## 3. Step-by-Step Procedure

### 3.1 Compiling the Technology Stack Matrix
Aggregate findings from Step 1, Step 2, and Step 3 into a consolidated technology profile:

```python
# $OUT_DIR/dossier/compile_tech_matrix.py
import json, os

out_dir = "$OUT_DIR"
matrix = {
    "Domain": "$DOMAIN",
    "Target URL": "$TARGET_URL",
    "Edge / CDN": "Cloudflare / Akamai / Fastly",
    "Rendering Architecture": "Unknown",
    "Frontend Framework": "Unknown",
    "Client State": "Unknown",
    "API Style": "REST / GraphQL",
    "Auth Strategy": "JWT / OAuth2 / Session Cookie"
}

# Read Step 1 Framework Profile
try:
    with open(f"{out_dir}/recon/framework_profile.json") as f:
        fw = json.load(f)
        matrix["Frontend Framework"] = ", ".join(fw.keys())
except Exception: pass

# Read Step 3 State Models
try:
    with open(f"{out_dir}/sources/module_catalog.json") as f:
        mc = json.load(f)
        matrix["Identified Libraries"] = ", ".join(mc.get("third_party", {}).keys())
except Exception: pass

with open(f"{out_dir}/dossier/tech_matrix.json", "w") as out:
    json.dump(matrix, out, indent=2)

print("Consolidated Tech Stack Matrix:", json.dumps(matrix, indent=2))
```

Run compiler:
```bash
python3 "$OUT_DIR/dossier/compile_tech_matrix.py"
```

---

### 3.2 Generating Architectural Mermaid Diagrams
Generate the system architecture blueprint:

```mermaid
flowchart TD
    subgraph Client ["Client Browser Runtime"]
        DOM["Virtual DOM / UI View"]
        State["State Store (Zustand / Redux)"]
        SW["Service Worker & CacheStorage"]
        ClientStorage["LocalStorage / IndexedDB"]
    end

    subgraph Edge ["Edge & CDN Layer"]
        CDN["Cloudflare / CloudFront CDN"]
        WAF["WAF & Bot Management"]
    end

    subgraph Backend ["Backend Infrastructure"]
        APIGW["API Gateway / Reverse Proxy"]
        REST["REST Microservices"]
        GQL["GraphQL Engine"]
        Realtime["WebSocket / SSE Hub"]
        AuthSvc["Auth & Token Service"]
    end

    DOM <--> State
    State <--> ClientStorage
    DOM <--> SW
    DOM -- "HTTPS Requests" --> CDN
    CDN --> WAF
    WAF --> APIGW
    APIGW --> REST
    APIGW --> GQL
    APIGW --> Realtime
    APIGW --> AuthSvc
```

Save to `$OUT_DIR/dossier/system_architecture.mermaid`.

---

### 3.3 Assembling the Master Architecture Dossier
Generate `$OUT_DIR/dossier/ARCHITECTURE_DOSSIER.md`:

```python
# $OUT_DIR/dossier/generate_dossier.py
import os, json

out_dir = "$OUT_DIR"
target = "$TARGET_URL"
domain = "$DOMAIN"

dossier_content = f"""# Reverse Engineering Architecture Dossier: {domain}
**Target URL**: `{target}`  
**Analysis Date**: Automatically Compiled  
**Status**: Completed (Steps 1 through 8)

---

## 1. Executive Summary & Technology Stack Matrix

| Architectural Layer | Technology Identified |
|---|---|
| **Edge / CDN Provider** | See `recon/edge_infrastructure.txt` |
| **Delivery Model** | SSR / SPA / SSG |
| **Frontend Framework** | React / Next.js / Vue / Nuxt |
| **Client State Management** | Zustand / Redux / Context |
| **API Paradigm** | REST / GraphQL / WebSockets |
| **Authentication Flow** | Bearer JWT / OAuth2 / HttpOnly Cookies |
| **Bot Mitigation** | Turnstile / Datadome / None |

---

## 2. Perimeter Reconnaissance & Framework Identity
Detailed in `recon/framework_profile.json` and `recon/csp_analysis.json`.
- **Content Security Policy**: Discovered origins and allowed script domains mapped.
- **Route Manifest**: Discovered public routes from `robots.txt` and `sitemap.xml`.

---

## 3. Asset & Source Tree Reconstruction
- Harvested bundles stored in `assets/bundles/`.
- Deobfuscated / reconstructed source code stored in `sources/`.
- Source maps evaluated and unpacked where available.

---

## 4. API Surface & Network Contracts
- Extracted REST endpoints: `api/discovered_endpoints.txt`
- Generated OpenAPI 3.0 contract: `api/specs/openapi.yaml`
- GraphQL operations & queries: `api/graphql/harvested_operations.txt`
- WebSockets & SSE connections: `api/websocket_endpoints.txt`

---

## 5. Storage, Auth & Session Lifecycle
- Persistent keys mapped in `storage/storage_keys_inventory.json`.
- Authentication sequence mapped in `storage/auth/auth_lifecycle.mermaid`.
- Service Worker offline cache policies analyzed in `storage/workers/`.

---

## 6. Business Logic & Proprietary Algorithms
- Identified pricing calculations, custom hashing, and client-side sorting in `dossier/logic/extracted_algorithms.json`.
- Discovered feature toggles cataloged in `dossier/logic/discovered_feature_flags.json`.
- Trust boundary evaluation documented in `dossier/logic/trust_boundary_audit.json`.

---

## 7. Local Mock Sandbox
A runnable offline API mock server has been scaffolded in `mock_sandbox/` to emulate the target's backend contracts locally.
"""

with open(f"{out_dir}/dossier/ARCHITECTURE_DOSSIER.md", "w") as f:
    f.write(dossier_content)

print(f"Master Dossier written to: {out_dir}/dossier/ARCHITECTURE_DOSSIER.md")
```

Run assembler:
```bash
python3 "$OUT_DIR/dossier/generate_dossier.py"
```

---

### 3.4 Scaffolding the Local Mock Sandbox
Generate a lightweight Express.js server that serves mock responses for the reverse-engineered endpoints:

```python
# $OUT_DIR/mock_sandbox/scaffold_mock.py
import json, os

sandbox_dir = "$OUT_DIR/mock_sandbox"
os.makedirs(sandbox_dir, exist_ok=True)

# 1. package.json
pkg = {
    "name": "reverse-engineered-mock-server",
    "version": "1.0.0",
    "description": "Local mock server replicating reverse-engineered API endpoints.",
    "main": "server.js",
    "scripts": {
        "start": "node server.js"
    },
    "dependencies": {
        "express": "^4.19.2",
        "cors": "^2.8.5"
    }
}
with open(f"{sandbox_dir}/package.json", "w") as f:
    json.dump(pkg, f, indent=2)

# 2. server.js
server_code = """const express = require('express');
const cors = require('cors');
const app = express();
const PORT = process.env.PORT || 4000;

app.use(cors());
app.use(express.json());

// Logging middleware
app.use((req, res, next) => {
    console.log(`[MOCK RECEIVED] ${req.method} ${req.url}`);
    next();
});

// Mock Healthcheck
app.get('/health', (req, res) => res.json({ status: 'ok', mock: true }));

// Default Wildcard Handler returning simulated JSON
app.all('*', (req, res) => {
    res.json({
        mock: true,
        method: req.method,
        path: req.path,
        query: req.query,
        body: req.body,
        message: 'Mock response synthesized from reverse-engineered API contract.'
    });
});

app.listen(PORT, () => {
    console.log(`Mock server running at http://localhost:${PORT}`);
});
"""

with open(f"{sandbox_dir}/server.js", "w") as f:
    f.write(server_code)

print("Scaffolded local mock server in:", sandbox_dir)
```

Run scaffolder:
```bash
python3 "$OUT_DIR/mock_sandbox/scaffold_mock.py"
```

---

## 4. Final Deliverables Checklist

- [ ] `$OUT_DIR/dossier/ARCHITECTURE_DOSSIER.md` — Complete, publication-grade reverse engineering report.
- [ ] `$OUT_DIR/dossier/tech_matrix.json` — Machine-readable summary of technology stack components.
- [ ] `$OUT_DIR/dossier/system_architecture.mermaid` — End-to-end system context diagram.
- [ ] `$OUT_DIR/mock_sandbox/` — Standalone, runnable local mock server for offline simulation.

---

## 5. Pipeline Completion Notice
The Web Application Reverse Engineering pipeline is fully completed. All artifacts, decompiled code trees, API contracts, and architecture blueprints are structured deterministically in `$OUT_DIR`.

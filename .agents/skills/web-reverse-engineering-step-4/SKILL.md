---
name: web-reverse-engineering-step-4
description: >-
  Step 4 of Web Application Reverse Engineering - API Surface, Schema Extraction & Network Contracts.
  Extracts REST endpoints, GraphQL queries/mutations, WebSocket protocols, and Server-Sent Events (SSE).
  Reconstructs API contracts into standardized OpenAPI 3.0 YAML/JSON and GraphQL SDL specifications.
domain: engineering
composable: true
---

# Web Reverse Engineering Step 4: API Surface, Schema Extraction & Network Contracts

This skill maps the complete backend communication surface of a web application by statically mining client bundles and unpacked sources. It reconstructs REST routes, extracts GraphQL queries/mutations, catalogs WebSocket events and SSE streams, and generates standardized OpenAPI 3.0 specifications.

---

## 1. Objectives

1. **Static REST Endpoint Mining**: Discover all internal and third-party HTTP endpoints, base URLs, and route patterns (`/api/v1/...`, `/api/v2/...`, `/v1/auth/...`).
2. **HTTP Verb & Parameter Mapping**: Correlate detected endpoints with HTTP methods (`GET`, `POST`, `PUT`, `DELETE`, `PATCH`), required path parameters, query strings, and payload shapes.
3. **GraphQL Schema & Operation Recovery**:
   - Probe the server for enabled GraphQL introspection (`__schema`).
   - If introspection is disabled, harvest client-side GraphQL query/mutation documents (`gql` tags) to reverse engineer the type system and operation catalogue.
4. **Realtime & Streaming Protocol Discovery**: Identify WebSocket endpoints (`wss://`), Socket.io events, Pusher/Ably channels, and Server-Sent Events (`EventSource`).
5. **Contract Synthesis**: Compile all discovered APIs into a machine-readable OpenAPI 3.0 YAML/JSON specification.

---

## 2. Directory Initialization

```bash
TARGET_URL="${1:-https://example.com}"
DOMAIN=$(echo "$TARGET_URL" | sed -e 's|^[^/]*//||' -e 's|[/:]|_|g')
OUT_DIR="./reverse_out/${DOMAIN}/api"
mkdir -p "$OUT_DIR"/graphql "$OUT_DIR"/specs
```

---

## 3. Step-by-Step Procedure

### 3.1 Static REST Endpoint Mining
Scan all deobfuscated and unpacked JavaScript files for URL patterns, API paths, and Axios/Fetch calls:

```python
# $OUT_DIR/extract_endpoints.py
import os, re, json

sources_dir = "./reverse_out/${DOMAIN}/sources"
endpoints = set()

# Regex patterns matching API paths
patterns = [
    r'["\'](/api/[a-zA-Z0-9_\-\/{}:]+)["\']',
    r'["\'](/v[0-9]+/[a-zA-Z0-9_\-\/{}:]+)["\']',
    r'["\'](https?://[a-zA-Z0-9_\.\-]+/api/[a-zA-Z0-9_\-\/{}:]+)["\']',
    r'baseURL\s*:\s*["\']([^"\']+)["\']',
    r'axios\.(get|post|put|delete|patch)\(\s*["\']([^"\']+)["\']'
]

for root, _, files in os.walk(sources_dir):
    for f in files:
        if not f.endswith(".js"): continue
        with open(os.path.join(root, f), "r", encoding="utf-8", errors="ignore") as stream:
            content = stream.read()
            for p in patterns:
                matches = re.findall(p, content)
                for m in matches:
                    if isinstance(m, tuple):
                        endpoints.add(f"{m[0].upper()} {m[1]}")
                    else:
                        endpoints.add(f"ENDPOINT: {m}")

with open("$OUT_DIR/discovered_endpoints.txt", "w") as out:
    for ep in sorted(endpoints):
        out.write(ep + "\n")

print(f"Discovered {len(endpoints)} unique endpoint patterns.")
```

Run extraction:
```bash
python3 "$OUT_DIR/extract_endpoints.py"
```

---

### 3.2 GraphQL Surface Analysis

#### A. Active Introspection Probe
Check if the server exposes schema introspection:

```bash
GRAPHQL_URL="${TARGET_URL%/}/graphql"
curl -s -X POST "$GRAPHQL_URL" \
  -H "Content-Type: application/json" \
  -d '{"query":"query IntrospectionQuery{__schema{queryType{name}mutationType{name}types{name kind}}}"}' \
  -o "$OUT_DIR/graphql/introspection_probe.json"

if grep -q '"types"' "$OUT_DIR/graphql/introspection_probe.json" 2>/dev/null; then
  echo "[SUCCESS] Full GraphQL Introspection is enabled at $GRAPHQL_URL"
  # Fetch full introspection schema if supported
  npx get-graphql-schema "$GRAPHQL_URL" > "$OUT_DIR/graphql/schema.graphql" 2>/dev/null
else
  echo "[INFO] GraphQL introspection disabled or endpoint not at /graphql. Proceeding with static extraction."
fi
```

#### B. Client-Side GraphQL Query/Mutation Harvesting
If introspection is blocked, extract all client-defined operations directly from the JavaScript modules:

```python
# $OUT_DIR/graphql/harvest_gql_operations.py
import os, re

sources_dir = "./reverse_out/${DOMAIN}/sources"
gql_ops = set()

# Match gql`...` or "query { ... }"
gql_pattern = re.compile(r'(query|mutation|subscription)\s+([a-zA-Z0-9_]+)\s*(\([^\)]*\))?\s*\{', re.MULTILINE)

for root, _, files in os.walk(sources_dir):
    for f in files:
        if not f.endswith(".js"): continue
        with open(os.path.join(root, f), "r", encoding="utf-8", errors="ignore") as stream:
            content = stream.read()
            for match in gql_pattern.finditer(content):
                op_type, op_name, params = match.groups()
                gql_ops.add(f"{op_type.upper()} {op_name}{params if params else ''}")

with open("$OUT_DIR/graphql/harvested_operations.txt", "w") as out:
    for op in sorted(gql_ops):
        out.write(op + "\n")

print(f"Harvested {len(gql_ops)} GraphQL operations from client code.")
```

Run harvester:
```bash
python3 "$OUT_DIR/graphql/harvest_gql_operations.py"
```

---

### 3.3 Realtime & Streaming Protocols (WebSockets & SSE)
Detect and document bidirectional communication:

```bash
# Search for WebSocket instantiations
grep -rnE 'new\s+WebSocket\(|wss?:\/\/' "./reverse_out/${DOMAIN}/sources" > "$OUT_DIR/websocket_endpoints.txt"

# Search for Socket.io / Pusher / Ably events
grep -rnE '\.on\(["\'](message|connect|update|join|leave|[a-zA-Z0-9_-]+)["\']' "./reverse_out/${DOMAIN}/sources" > "$OUT_DIR/realtime_events.txt"

# Search for Server-Sent Events (SSE)
grep -rnE 'new\s+EventSource\(' "./reverse_out/${DOMAIN}/sources" > "$OUT_DIR/sse_endpoints.txt"
```

---

### 3.4 OpenAPI 3.0 Specification Generation
Synthesize the discovered REST routes into a baseline OpenAPI YAML definition:

```python
# $OUT_DIR/specs/generate_openapi.py
import re, yaml

endpoints_file = "$OUT_DIR/discovered_endpoints.txt"
openapi = {
    "openapi": "3.0.3",
    "info": {
        "title": "Reverse-Engineered API Contract",
        "version": "1.0.0",
        "description": "Automatically reconstructed from client bundle AST analysis."
    },
    "paths": {}
}

with open(endpoints_file, "r") as f:
    for line in f:
        line = line.strip()
        if not line or not line.startswith(("/api", "GET /api", "POST /api", "PUT /api", "DELETE /api")):
            continue
            
        parts = line.split(" ", 1)
        if len(parts) == 2:
            method = parts[0].lower()
            path = parts[1]
        else:
            method = "get"
            path = parts[0].replace("ENDPOINT: ", "")
            
        path = path.split("?")[0]
        if not path.startswith("/"):
            continue

        if path not in openapi["paths"]:
            openapi["paths"][path] = {}
            
        openapi["paths"][path][method] = {
            "summary": f"Discovered client endpoint",
            "responses": {
                "200": {"description": "Successful response"},
                "400": {"description": "Bad request"}
            }
        }

with open("$OUT_DIR/specs/openapi.yaml", "w") as out:
    yaml.dump(openapi, out, sort_keys=False)

print(f"Generated OpenAPI 3.0 specification with {len(openapi['paths'])} paths.")
```

Run generator:
```bash
python3 "$OUT_DIR/specs/generate_openapi.py"
```

---

## 4. Deliverables Checklist

- [ ] `$OUT_DIR/discovered_endpoints.txt` — Comprehensive catalog of extracted REST routes.
- [ ] `$OUT_DIR/graphql/harvested_operations.txt` — Harvested GraphQL queries, mutations, and subscriptions.
- [ ] `$OUT_DIR/websocket_endpoints.txt` & `$OUT_DIR/sse_endpoints.txt` — Realtime communication endpoints.
- [ ] `$OUT_DIR/specs/openapi.yaml` — Synthesized OpenAPI 3.0 schema ready for mock generation.

---

## 5. Hand-off to Step 5
With API routes and network contracts mapped:
1. Provide the authentication endpoints (`/auth/login`, `/oauth/token`) to **`web-reverse-engineering-step-5`** for session and storage analysis.
2. Forward the discovered endpoints to **`web-reverse-engineering-step-6`** to guide targeted dynamic traffic interception.

---
name: web-reverse-engineering-step-3
description: >-
  Step 3 of Web Application Reverse Engineering - Client Deobfuscation, AST Parsing & State Architecture.
  De-minifies and unpacks obfuscated JS bundles using webcrack and AST transformations, extracts Webpack/Rollup
  module dependency graphs, and reconstructs client state management architecture (Redux, Zustand, Pinia, Context).
domain: engineering
composable: true
---

# Web Reverse Engineering Step 3: Client Deobfuscation, AST Parsing & State Architecture

This skill transforms minified or obfuscated client JavaScript bundles into readable, modular code, unrolls control-flow flattening, unpacks Webpack/Vite module registries, and reconstructs the client-side state architecture and component hierarchy.

---

## 1. Objectives

1. **Automated Bundle Deobfuscation & Unpacking**: Execute `webcrack` and AST passes to resolve string array encodings, un-flatten control flow, restore variable structures, and extract individual module files.
2. **Third-Party vs First-Party Code Separation**: Distinguish framework runtime libraries (React, Vue, Axios, TanStack Query) from custom proprietary application logic.
3. **State Architecture Extraction**: Reverse engineer client-side state management patterns:
   - **Redux / Redux Toolkit**: Slices, action creators, reducers, and initial store configurations.
   - **Zustand**: Stores created via `create((set, get) => ...)`.
   - **Vuex / Pinia**: State properties, getters, actions, and mutations.
   - **React Context**: Providers, consumers, and hook abstractions (`useAuth`, `useCart`).
4. **Component & Route Hierarchy Reconstruction**: Map route definitions (React Router, Next.js page components), form validation schemas (Zod, Yup), and presentation hierarchies.

---

## 2. Directory Initialization

```bash
TARGET_URL="${1:-https://example.com}"
DOMAIN=$(echo "$TARGET_URL" | sed -e 's|^[^/]*//||' -e 's|[/:]|_|g')
OUT_DIR="./reverse_out/${DOMAIN}"
mkdir -p "$OUT_DIR"/sources/decompiled "$OUT_DIR"/sources/state_models
```

---

## 3. Step-by-Step Procedure

### 3.1 Automated Bundle Deobfuscation & Unpacking with Webcrack
`webcrack` parses JavaScript Abstract Syntax Trees (AST) using Babel to remove obfuscator patterns (obfuscator.io, Webpack module wrappers):

```bash
# Verify webcrack availability
if ! command -v npx &> /dev/null; then
  echo "Node.js / npx is required for deobfuscation."
  exit 1
fi

# Run webcrack on harvested main bundles
for bundle in "$OUT_DIR"/assets/bundles/*.js; do
  [ -f "$bundle" ] || continue
  BASE=$(basename "$bundle" .js)
  TARGET_UNPACK_DIR="$OUT_DIR/sources/decompiled/$BASE"
  mkdir -p "$TARGET_UNPACK_DIR"
  
  echo "Deobfuscating and unpacking: $BASE"
  npx webcrack "$bundle" -o "$TARGET_UNPACK_DIR" --unpack
done
```

If `webcrack` is not installed globally, `npx webcrack` will fetch and run it automatically.

---

### 3.2 Inspecting Unpacked Modules & Library Fingerprinting
Catalog all extracted module files by scanning for telltale package strings:

```python
# $OUT_DIR/sources/fingerprint_modules.py
import os, glob, re, json

decompiled_root = "$OUT_DIR/sources/decompiled"
catalog = {"third_party": {}, "first_party": []}

signatures = {
    "react": r'react\.development|react\.production|__SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED',
    "redux": r'createSlice|configureStore|\@reduxjs\/toolkit',
    "zustand": r'create\(\s*\(set\s*,\s*get\)',
    "axios": r'axios\.create|Axios\.prototype',
    "tanstack_query": r'useQuery|useMutation|QueryClient',
    "zod": r'z\.object|z\.string|z\.infer',
    "crypto_js": r'CryptoJS\.AES|CryptoJS\.enc',
    "jwt_decode": r'jwt_decode|token\.split\("\."\)'
}

for root, _, files in os.walk(decompiled_root):
    for f in files:
        if not f.endswith(".js"): continue
        path = os.path.join(root, f)
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as stream:
                content = stream.read(20000) # Read initial 20KB
                
            matched = False
            for lib, pattern in signatures.items():
                if re.search(pattern, content):
                    catalog["third_party"].setdefault(lib, []).append(path)
                    matched = True
                    break
                    
            if not matched:
                catalog["first_party"].append(path)
        except Exception:
            pass

with open("$OUT_DIR/sources/module_catalog.json", "w") as out:
    json.dump(catalog, out, indent=2)

print(f"Discovered {len(catalog['first_party'])} first-party modules.")
print(f"Identified third-party libraries: {list(catalog['third_party'].keys())}")
```

Run classification:
```bash
python3 "$OUT_DIR/sources/fingerprint_modules.py"
```

---

### 3.3 State Architecture & Store Schema Reverse Engineering
Locate and extract the application's central client state stores.

#### A. Zustand Store Recovery
Search for `create(...)` store definitions:

```bash
grep -rnE 'create\(\s*\(\s*set\s*,\s*get\s*\)\s*=>' "$OUT_DIR/sources/decompiled/" > "$OUT_DIR/sources/state_models/zustand_stores.txt"
```

#### B. Redux Slices & Reducers
Search for Redux Toolkit slice signatures:

```python
# $OUT_DIR/sources/state_models/extract_redux.py
import re, glob, json

store_data = {}

for js_file in glob.glob("$OUT_DIR/sources/decompiled/**/*.js", recursive=True):
    with open(js_file, "r", encoding="utf-8", errors="ignore") as f:
        code = f.read()
    
    # Match createSlice calls
    slices = re.findall(r'name\s*:\s*["\']([a-zA-Z0-9_-]+)["\']\s*,\s*initialState\s*:\s*(\{.*?\})', code, re.DOTALL)
    for name, init_state in slices:
        store_data[name] = init_state[:300] + "..." if len(init_state) > 300 else init_state

with open("$OUT_DIR/sources/state_models/redux_slices.json", "w") as out:
    json.dump(store_data, out, indent=2)
print("Extracted Redux Slices:", list(store_data.keys()))
```

Run extractor:
```bash
python3 "$OUT_DIR/sources/state_models/extract_redux.py"
```

---

### 3.4 Form Validation Schemas & Data Models (Zod / Yup)
Extract validation schemas to understand API payload requirements:

```bash
grep -rnE 'z\.object\(\{' "$OUT_DIR/sources/decompiled/" -A 10 > "$OUT_DIR/sources/state_models/zod_schemas.txt"
```

---

## 4. Deliverables Checklist

- [ ] `$OUT_DIR/sources/decompiled/` — De-minified and unpacked JavaScript modules.
- [ ] `$OUT_DIR/sources/module_catalog.json` — Categorized first-party vs third-party source files.
- [ ] `$OUT_DIR/sources/state_models/` — Extracted Zustand/Redux stores and Zod validation models.
- [ ] `$OUT_DIR/sources/state_architecture_summary.md` — Synthesized overview of state stores and actions.

---

## 5. Hand-off to Step 4
With unpacked first-party code and validation schemas ready:
1. Provide the deobfuscated module paths to **`web-reverse-engineering-step-4`** for static API endpoint and GraphQL query harvesting.
2. Share identified Zod validation models to assist in generating accurate OpenAPI 3.0 request/response bodies.

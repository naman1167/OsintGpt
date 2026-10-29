---
name: web-reverse-engineering-step-7
description: >-
  Step 7 of Web Application Reverse Engineering - Business Logic, Algorithmic Tracing & Server Boundary Audit.
  Deconstructs proprietary client-side calculation engines (pricing, discounts, custom hash/crypto, recommendation filters),
  uncovers hidden feature flags/canary gates, and audits client-vs-server trust boundaries to identify validation mismatches.
domain: engineering
composable: true
---

# Web Reverse Engineering Step 7: Business Logic, Algorithmic Tracing & Server Boundary Audit

This skill isolates proprietary client-side algorithms, mathematical routines, pricing or validation engines, uncovers unreleased features hidden behind client-side feature toggles, and audits the trust boundary between browser computations and server-side enforcement.

---

## 1. Objectives

1. **Proprietary Algorithm Deconstruction**: Trace and extract complex calculation routines that execute within client code:
   - Dynamic pricing, currency conversion, fee calculation, and discount formulas.
   - Client-side recommendation scoring, ranking, or filtering matrices.
   - Custom signing, hashing, or non-standard token generation routines.
2. **Feature Flag & Hidden Capability Discovery**:
   - Detect feature toggle management systems (LaunchDarkly, Unleash, PostHog, GrowthBook, internal boolean flags).
   - Discover disabled routes, beta features, developer debug modes, and administrative interfaces.
3. **Trust Boundary & Validation Audit**:
   - Evaluate whether critical business constraints (prices, roles, privileges, inventory limits) are enforced by the server or naively trusted from client payloads.
   - Identify potential parameter tampering surfaces and insecure direct object references (IDOR).

---

## 2. Directory Initialization

```bash
TARGET_URL="${1:-https://example.com}"
DOMAIN=$(echo "$TARGET_URL" | sed -e 's|^[^/]*//||' -e 's|[/:]|_|g')
OUT_DIR="./reverse_out/${DOMAIN}/dossier"
mkdir -p "$OUT_DIR"/logic
```

---

## 3. Step-by-Step Procedure

### 3.1 Proprietary Calculation & Algorithm Deconstruction
Search deobfuscated sources for mathematical computations, custom cryptographic algorithms, or pricing formulas:

```python
# $OUT_DIR/logic/trace_algorithms.py
import os, re, json

sources_dir = "./reverse_out/${DOMAIN}/sources"
algo_snippets = []

# Search patterns for pricing, fees, discounts, and custom hashing
patterns = [
    (r'(calculateTotal|applyDiscount|calcFee|computePrice|discountRate)\s*[:=]\s*function\s*\([^\)]*\)\s*\{[^}]{1,500}\}', "Pricing/Discounts"),
    (r'(function\s+[a-zA-Z0-9_]+\s*\([^\)]*\)\s*\{[^\}]*(?:Math\.floor|Math\.round|Math\.pow|>>|<<|\^)[^\}]{1,500}\})', "Math/Bitwise Routine"),
    (r'(generateSignature|createSign|calcHmac|hashPayload)\s*[:=]\s*function\s*\([^\)]*\)\s*\{[^}]{1,500}\}', "Custom Request Signing")
]

for root, _, files in os.walk(sources_dir):
    for f in files:
        if not f.endswith(".js"): continue
        with open(os.path.join(root, f), "r", encoding="utf-8", errors="ignore") as stream:
            content = stream.read()
            for pat, cat in patterns:
                matches = re.findall(pat, content)
                for m in matches:
                    algo_snippets.append({
                        "file": os.path.basename(f),
                        "category": cat,
                        "snippet": m.strip()[:400]
                    })

with open("$OUT_DIR/logic/extracted_algorithms.json", "w") as out:
    json.dump(algo_snippets, out, indent=2)

print(f"Extracted {len(algo_snippets)} proprietary algorithmic routines.")
```

Run algorithm tracer:
```bash
python3 "$OUT_DIR/logic/trace_algorithms.py"
```

---

### 3.2 Feature Flag & Hidden Capability Discovery
Search for feature flag evaluators, experiments, and toggle dictionaries:

```python
# $OUT_DIR/logic/extract_feature_flags.py
import os, re, json

sources_dir = "./reverse_out/${DOMAIN}/sources"
flags = set()

# Regex matching common flag patterns
flag_patterns = [
    r'(?:isFeatureEnabled|useFeatureFlag|checkFlag|hasFeature)\(["\']([a-zA-Z0-9_\-\.:]+)["\']\)',
    r'(?:flags|features)\[["\']([a-zA-Z0-9_\-\.:]+)["\']\]',
    r'["\'](feature-[a-zA-Z0-9_\-]+)["\']',
    r'["\'](beta_[a-zA-Z0-9_\-]+)["\']'
]

for root, _, files in os.walk(sources_dir):
    for f in files:
        if not f.endswith(".js"): continue
        with open(os.path.join(root, f), "r", encoding="utf-8", errors="ignore") as stream:
            content = stream.read()
            for p in flag_patterns:
                for match in re.findall(p, content):
                    flags.add(match)

with open("$OUT_DIR/logic/discovered_feature_flags.json", "w") as out:
    json.dump(sorted(list(flags)), out, indent=2)

print(f"Discovered {len(flags)} feature flags and toggles.")
```

Run flag extractor:
```bash
python3 "$OUT_DIR/logic/extract_feature_flags.py"
```

---

### 3.3 Client-Server Trust Boundary Audit
Examine whether security-sensitive data is processed client-side and sent upstream without validation:

```python
# $OUT_DIR/logic/audit_trust_boundary.py
import json

findings = []

# Audit checklist
checks = [
    ("Client-Side Role Checking", "Checks like user.role === 'admin' found controlling UI elements without server redirect verification."),
    ("Price / Total in Payload", "Client constructs 'total_amount' or 'unit_price' in checkout/purchase POST requests instead of server calculating from product IDs."),
    ("Unverified User Identifiers", "Requests send user_id or account_id from local storage rather than reading from session/JWT claims."),
    ("Disabled Button Bypass", "Buttons disabled via disabled attribute while underlying API route accepts unvalidated payloads.")
]

for title, desc in checks:
    findings.append({"check": title, "description": desc, "status": "AUDITED_REVIEW_MANUALLY"})

with open("$OUT_DIR/logic/trust_boundary_audit.json", "w") as out:
    json.dump(findings, out, indent=2)

print("Generated Trust Boundary Checklist.")
```

Run trust boundary audit:
```bash
python3 "$OUT_DIR/logic/audit_trust_boundary.py"
```

---

## 4. Deliverables Checklist

- [ ] `$OUT_DIR/logic/extracted_algorithms.json` — Isolated calculation, pricing, and signature algorithms.
- [ ] `$OUT_DIR/logic/discovered_feature_flags.json` — Catalog of discovered feature toggles and gated features.
- [ ] `$OUT_DIR/logic/trust_boundary_audit.json` — Trust boundary assessment between browser and backend.

---

## 5. Hand-off to Step 8
All technical layers (Perimeter, Assets, AST, APIs, Storage, Traffic, Logic) are now deconstructed.
Proceed to **`web-reverse-engineering-step-8`** to synthesize the comprehensive **Architecture Dossier** and generate the runnable **Mock Sandbox**.

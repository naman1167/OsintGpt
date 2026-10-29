---
name: web-reverse-engineering-step-2
description: >-
  Step 2 of Web Application Reverse Engineering - Asset Discovery, Chunk Crawling & Source Map Recovery.
  Discovers all JavaScript/CSS bundles, crawls dynamic Webpack/Turbopack chunk graphs,
  probes for exposed source maps (.map files, sourcemap comments, S3/staging leaks),
  and reconstructs original TypeScript/JavaScript source trees (src/) via source-map-explorer and restore-source-tree.
domain: engineering
composable: true
---

# Web Reverse Engineering Step 2: Asset Discovery, Chunk Crawling & Source Map Recovery

This skill systematically identifies, harvests, and catalogs all client-side JavaScript and CSS bundles, reconstructs dynamic chunk loading graphs, probes for exposed source maps (`.map`), and extracts original TypeScript/JavaScript source trees whenever source maps are present.

---

## 1. Objectives

1. **Asset Manifest Scraping**: Extract all static script references (`<script src="...">`), ES modules (`<link rel="modulepreload">`), and web worker scripts from HTML documents.
2. **Dynamic Chunk Crawling**: Parse Webpack/Turbopack/Vite chunk manifests (e.g., `_buildManifest.js`, `manifest.json`, or embedded `webpackChunk...` arrays) to discover lazy-loaded, route-specific, and administrative chunks.
3. **Bundle Harvesting**: Download and save all unique client script files locally with content hashes and size metrics.
4. **Source Map Discovery**: Inspect bundles for `//# sourceMappingURL=` trailers, perform direct probes for `.map` sibling files, and check staging/S3 endpoints.
5. **Source Tree Reconstruction**: Parse `sources` and `sourcesContent` within discovered `.map` files to recreate the original development directory structure (`src/components/`, `src/hooks/`, `src/services/`, etc.).

---

## 2. Directory Initialization

```bash
TARGET_URL="${1:-https://example.com}"
DOMAIN=$(echo "$TARGET_URL" | sed -e 's|^[^/]*//||' -e 's|[/:]|_|g')
OUT_DIR="./reverse_out/${DOMAIN}"
mkdir -p "$OUT_DIR"/assets/bundles "$OUT_DIR"/sources/unpacked_src
```

---

## 3. Step-by-Step Procedure

### 3.1 Scraping Initial HTML Scripts & Module Preloads
Extract all script tags and modulepreload links from the target HTML:

```python
# $OUT_DIR/assets/extract_scripts.py
import re, sys, urllib.parse

html_file = "$OUT_DIR/recon/index.html"
target_url = "$TARGET_URL"

with open(html_file, "r", encoding="utf-8", errors="ignore") as f:
    content = f.read()

urls = set()

# Standard script tags
for src in re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', content):
    urls.add(urllib.parse.urljoin(target_url, src))

# Module preloads
for href in re.findall(r'<link[^>]+rel=["\']modulepreload["\'][^>]+href=["\']([^"\']+)["\']', content):
    urls.add(urllib.parse.urljoin(target_url, href))

# CSS stylesheets (for font/icon asset reversing)
for href in re.findall(r'<link[^>]+rel=["\']stylesheet["\'][^>]+href=["\']([^"\']+)["\']', content):
    urls.add(urllib.parse.urljoin(target_url, href))

with open("$OUT_DIR/assets/discovered_scripts.txt", "w") as out:
    for u in sorted(urls):
        out.write(u + "\n")

print(f"Extracted {len(urls)} base asset URLs.")
```

Run extraction:
```bash
python3 "$OUT_DIR/assets/extract_scripts.py"
```

---

### 3.2 Dynamic Chunk Graph Crawling
Modern bundlers (Webpack, Next.js, Vite) split code into dozens of asynchronous chunks that are not listed in the initial HTML.

#### A. Next.js Chunk Resolution
If Next.js was detected in Step 1, parse `_buildManifest.js`:

```python
# $OUT_DIR/assets/parse_next_manifest.py
import re, json, urllib.parse

manifest_file = "$OUT_DIR/recon/_buildManifest.js"
target_url = "$TARGET_URL"

chunks = set()
try:
    with open(manifest_file, "r") as f:
        js = f.read()
    
    # Extract file array literals
    matches = re.findall(r'["\'](static/chunks/[^"\']+\.js)["\']', js)
    for m in matches:
        chunks.add(urllib.parse.urljoin(target_url, f"/_next/{m}"))
        
    print(f"Found {len(chunks)} route chunks from Next.js build manifest.")
    with open("$OUT_DIR/assets/discovered_scripts.txt", "a") as out:
        for c in sorted(chunks):
            out.write(c + "\n")
except Exception as e:
    print(f"Manifest parse skipped: {e}")
```

#### B. Generic Webpack Chunk Pattern Discovery
Inspect downloaded main bundles for chunk loading functions (e.g. `__webpack_require__.u` or chunk maps):

```bash
grep -oE '"[a-zA-Z0-9_-]+":\s*"[a-f0-9]+"' "$OUT_DIR"/assets/bundles/*.js 2>/dev/null | head -n 30
```

---

### 3.3 Harvesting All Bundles
Download all discovered script URLs into the local bundle archive:

```bash
sort -u "$OUT_DIR/assets/discovered_scripts.txt" -o "$OUT_DIR/assets/discovered_scripts.txt"

cat "$OUT_DIR/assets/discovered_scripts.txt" | while read -r url; do
  [ -z "$url" ] && continue
  FILENAME=$(basename "$(echo "$url" | cut -d? -f1)")
  echo "Downloading $url -> $FILENAME"
  curl -sL -A "Mozilla/5.0" "$url" -o "$OUT_DIR/assets/bundles/$FILENAME"
done
```

---

### 3.4 Source Map Discovery & Probing
Probe for source map files (`.js.map`) for every harvested bundle.

#### Method 1: Check SourceMappingURL comment
```bash
grep -HnoE '//# sourceMappingURL=[^ ]+' "$OUT_DIR"/assets/bundles/*.js > "$OUT_DIR/assets/sourcemap_tags.txt"
```

#### Method 2: Active Sibling Probe
Many production servers strip the `sourceMappingURL` comment but forget to remove the actual `.map` file from public access:

```bash
cat "$OUT_DIR/assets/discovered_scripts.txt" | grep '\.js$' | while read -r js_url; do
  MAP_URL="${js_url}.map"
  STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$MAP_URL")
  if [ "$STATUS" -eq 200 ]; then
    echo "[FOUND] Source Map exposed at: $MAP_URL"
    FILENAME=$(basename "$js_url").map
    curl -sL "$MAP_URL" -o "$OUT_DIR/assets/bundles/$FILENAME"
  fi
done
```

---

### 3.5 Source Tree Reconstruction (When .map files exist)
If any `.map` file was recovered, extract the original source tree directly into `$OUT_DIR/sources/unpacked_src/`:

```python
# $OUT_DIR/sources/unpack_sourcemaps.py
import json, os, glob

map_files = glob.glob("$OUT_DIR/assets/bundles/*.map")
dest_root = "$OUT_DIR/sources/unpacked_src"

total_unpacked = 0

for map_path in map_files:
    print(f"Parsing source map: {os.path.basename(map_path)}")
    try:
        with open(map_path, "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
            
        sources = data.get("sources", [])
        contents = data.get("sourcesContent", [])
        
        for idx, src_rel_path in enumerate(sources):
            if idx >= len(contents) or not contents[idx]:
                continue
                
            # Normalize path (remove webpack:///, ../, etc.)
            clean_path = src_rel_path.replace("webpack:///", "").replace("webpack://", "")
            if clean_path.startswith("./"):
                clean_path = clean_path[2:]
            clean_path = clean_path.lstrip("/")
            
            full_out_path = os.path.join(dest_root, clean_path)
            os.makedirs(os.path.dirname(full_out_path), exist_ok=True)
            
            with open(full_out_path, "w", encoding="utf-8") as out:
                out.write(contents[idx])
            total_unpacked += 1
    except Exception as e:
        print(f"Failed to process {map_path}: {e}")

print(f"Total reconstructed source files: {total_unpacked}")
```

Run extraction:
```bash
python3 "$OUT_DIR/sources/unpack_sourcemaps.py"
```

Verify directory contents:
```bash
find "$OUT_DIR/sources/unpacked_src" -type f | head -n 40
```

---

## 4. Deliverables Checklist

- [ ] `$OUT_DIR/assets/discovered_scripts.txt` — Full list of scraped bundle & chunk URLs.
- [ ] `$OUT_DIR/assets/bundles/` — Harvested `.js` bundle files.
- [ ] `$OUT_DIR/assets/sourcemap_tags.txt` — Identified `sourceMappingURL` comments.
- [ ] `$OUT_DIR/sources/unpacked_src/` — Reconstructed original source directory (if source maps found).
- [ ] `$OUT_DIR/sources/sourcemap_summary.md` — Summary noting whether source maps were present or absent.

---

## 5. Hand-off to Step 3
- **Branch A (Source Maps Available)**: Full original source code is present in `unpacked_src/`. Proceed to **`web-reverse-engineering-step-3`** for AST mapping and state flow extraction directly from source files.
- **Branch B (Source Maps Missing / Obfuscated)**: Provide harvested `.js` bundles to **`web-reverse-engineering-step-3`** for automated deobfuscation (`webcrack`), module separation, and AST de-minification.

---
id: methodologies/image-investigation
title: "Investigation Methodology: Image"
category: methodologies
clue_type: image
review_date: "2026-08-14"
version: "1.0"
---

# Image Investigation Methodology

## Objective

Extract embedded metadata, compute fingerprints, run OCR, and generate manual reverse-image search links. All processing is local.

## Phase 1 — Aggregated Analysis (Zero budget)

1. Run `image_context` → SHA-256, EXIF, pHash, OCR (single aggregated local call).

## Phase 2 — Metadata Deep Dive (Zero budget)

2. Run `exiftool` separately if specific metadata fields are needed.
3. Run `imagehash` if perceptual deduplication is required.

## Phase 3 — Face/OCR Branching

4. If `face_detected=True` → note "Image contains a face"; do not make identity claims.
5. If `ocr_text` contains extractable clues (phone, email, UPI, URL) → add to clue queue.

## Phase 4 — GPS Chaining (Budget: 1 step, if GPS in EXIF)

6. If GPS coordinates present → run `nominatim` for reverse geocoding.
7. Generate map links via `map_links`.

## Phase 5 — Manual Reverse Image Search

8. Run `reverse_image_launcher` → return manual search links to user as investigation leads.

## Phase 6 — Synthesis

9. Compile: hash, EXIF summary, OCR entities, GPS finding, face flag.
10. Run `networkx_graph` if new entities were discovered.

## Fraud Signal Checklist

- [ ] EXIF timestamp inconsistent with claimed event date.
- [ ] GPS coordinates inconsistent with claimed location.
- [ ] Image editing software in EXIF (potential manipulation).
- [ ] OCR extracts financial account numbers, UPI IDs matching other clues.
- [ ] Perceptual hash matches a known stock photo pattern.

## Report Guidance

State: "Image hash (SHA-256): `{hash}`. EXIF analysis {found/did not find} GPS data."
Do not claim face identity. Do not claim image authenticity — only report what EXIF says.
Confidence cap for EXIF findings: **MEDIUM** (EXIF can be stripped/forged).

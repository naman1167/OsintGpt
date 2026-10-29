---
id: tools/image-analysis
tool_id: image_context,exiftool,imagehash,face_quality,tesseract,reverse_image_launcher
title: "Tool Runbook: Image Analysis Stack"
category: tools
input_types: [image]
risk_level: low
network_required: false
review_date: "2026-08-14"
version: "1.0"
---

# Image Analysis Stack — Runbook

## Overview

All image analysis tools run **100% locally**. No image data is sent to external services.
`reverse_image_launcher` generates manual search links only — it does not upload the image automatically.

### Stack

1. **image_context** — Aggregates all local results: hash, EXIF, pHash, OCR.
2. **exiftool** — Reads embedded EXIF/XMP/IPTC metadata from image file.
3. **imagehash** — Perceptual hash for visual deduplication.
4. **face_quality** — Basic face detection for quality assessment (no identity).
5. **tesseract** — OCR text extraction.
6. **reverse_image_launcher** — Generates manual search links (Google Lens, Bing, TinEye, Yandex).

## When to Use

- Clue type is `image`.
- User attaches a screenshot, profile photo, document image, or QR code.
- Need to check if image is recycled, manipulated, or contains embedded metadata.

## What the Stack Produces

| Field           | Source       | Description                                            |
|-----------------|--------------|--------------------------------------------------------|
| sha256_hash     | image_context| Content-level fingerprint                              |
| perceptual_hash | imagehash    | Visual similarity fingerprint                          |
| exif_data       | exiftool     | Camera, GPS, timestamps, software used                 |
| gps_coords      | exiftool     | Embedded GPS coordinates (if present)                  |
| ocr_text        | tesseract    | Text extracted from image                              |
| face_detected   | face_quality | Boolean — face present (no identity claim)             |
| reverse_links   | reverse_img  | Manual search URLs for human follow-up                 |

## Key Fraud Indicators to Note

- EXIF timestamp predates claimed event date: Fabrication indicator.
- GPS coordinates in EXIF inconsistent with claimed location.
- Perceptual hash matches known stock photo (requires manual reverse image check).
- OCR text contains financial account numbers, UPI IDs, or phone numbers → extract as new clues.
- Software field shows photo editing tools: May indicate manipulation.
- `face_detected=True` on a claimed document → might be a photo used as fake ID.

## Chaining Guidance

- OCR text → extract entities (phone, email, UPI, URL) and add to clue queue.
- GPS coordinates → pass to `nominatim` for reverse geocoding (budget permitting).
- Reverse image links → present to user as manual investigation leads; do not auto-open.

## Critical Privacy Rule

**No identity claim from face detection.**
`face_quality` only assesses face presence and quality. It does not identify who the person is.
Never state "this is a photo of [name]" based on face detection alone.

## Limitations

- Tesseract OCR accuracy varies by image quality and font.
- EXIF data can be stripped or forged; its absence is not evidence of authenticity.
- Perceptual hash comparison requires a reference hash database for meaningful matches.

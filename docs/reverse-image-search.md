# Public Reverse-Image Search Launchers & Context Architecture

## Overview
FraudTrace provides a safe, privacy-focused framework for manual reverse-image search launching and local image context aggregation.

## Key Principles & Safety Boundaries
1. **Zero Automatic Upload**: Images are NEVER automatically uploaded to external search engines. The framework generates manual browser launch URLs for investigator review.
2. **Privacy Warnings**: All generated links present explicit privacy warnings before the investigator opens them.
3. **No Facial Recognition**: Face-search engines (e.g. PimEyes, FaceCheck.ID) are excluded.
4. **Investigative Leads Only**: Matches are explicitly labelled as investigative leads, NOT proof of identity or guilt.
5. **Prompt Injection Safety**: OCR text extracted from images is treated as untrusted user data. Automated injection detection flags suspicious text.

## Tools
- `reverse_image_launcher`: Generates manual launch URLs for Google Lens, Bing Visual Search, Yandex Images, and TinEye.
- `image_context`: Local aggregator combining file checksums (SHA-256), EXIF tags, perceptual hashes (pHash), and OCR text with prompt-injection checks.

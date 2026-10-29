---
name: osintgpt-helper-metadata-exif
description: >-
  Forensic metadata extraction for media and documents (JPEG, PNG, PDF, DOCX),
  ExifTool analysis, GPS coordinate mapping, author identification, and reverse image searching.
  Triggers on: 'exif', 'metadata', 'analyze image', 'photo forensics', 'extract metadata',
  'gps coordinates', 'reverse image search', or when processing uploaded files in OsintGpt.
domain: osint
composable: true
---

# osintgpt-helper-metadata-exif

Files and images leaked or shared online retain embedded technical metadata: camera serial numbers, GPS latitude and longitude, author names, company network printer paths, operating system versions, and edit timestamps.

---

## 1. Supported Document & Media Types

| Format | Forensic Vectors | Primary Tooling |
| :--- | :--- | :--- |
| **JPEG / HEIC / TIFF** | EXIF, GPS coordinates, Camera Make/Model, SubSecTime, Lens ID | `exiftool`, `pillow` |
| **PNG** | Textual chunks (`tEXt`, `zTXt`, `iTXt`), Software signature | `pngcheck`, `exiftool` |
| **PDF** | CreationDate, ModDate, Author, Creator tool, Producer, Embedded fonts | `pdfinfo`, `exiftool`, `pypdf` |
| **DOCX / XLSX** | `docProps/core.xml`, `app.xml`, LastModifiedBy, Revision, Template | `unzip`, `exiftool` |

---

## 2. ExifTool Analysis Standards

Always output clean JSON for programmatic digestion:
```bash
# Extract all metadata in structured JSON
exiftool -j -G -a -u -coordFormat "%.6f" target_file.jpg
```

### Python Forensic Extractor Blueprint:
```python
import subprocess
import json

def extract_file_metadata(filepath: str) -> dict:
    try:
        cmd = ["exiftool", "-j", "-G", "-coordFormat", "%.6f", filepath]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)[0]
        
        # High-value fields extraction
        return {
            "file_name": data.get("File:FileName"),
            "file_size": data.get("File:FileSize"),
            "mime_type": data.get("File:MIMEType"),
            "camera_make": data.get("EXIF:Make"),
            "camera_model": data.get("EXIF:Model"),
            "software": data.get("EXIF:Software") or data.get("PDF:Producer"),
            "create_date": data.get("EXIF:CreateDate") or data.get("PDF:CreateDate"),
            "author": data.get("PDF:Author") or data.get("XMP:Creator"),
            "gps_latitude": data.get("Composite:GPSLatitude"),
            "gps_longitude": data.get("Composite:GPSLongitude"),
            "google_maps_link": f"https://www.google.com/maps?q={data.get('Composite:GPSLatitude')},{data.get('Composite:GPSLongitude')}" if data.get("Composite:GPSLatitude") else None
        }
    except Exception as e:
        return {"error": str(e)}
```

---

## 3. Reverse Image Search Protocol

When an avatar or evidence photo is isolated:
1. **Google Lens**:
   `https://lens.google.com/uploadbyurl?url={public_image_url}`
2. **Yandex Visual Search** (highest accuracy for faces and Slavic/European social accounts):
   `https://yandex.com/images/search?rpt=imageview&url={public_image_url}`
3. **TinEye** (best for historical image tracking and earliest publication date):
   `https://tineye.com/search?url={public_image_url}`

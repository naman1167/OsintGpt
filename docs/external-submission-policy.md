# External Submission & Abuse Reporting Policy

## 1. Zero Automated Submissions Policy

FraudTrace operates strictly as a **passive investigation assistant**.

### Core Constraints:
- **No Automatic File Uploads**: User-provided evidence files, documents, and disk images are processed locally (hashing, EXIF, perceptual hashing, OCR) and never submitted to VirusTotal, Hybrid-Analysis, urlscan.io, or other public multi-scanners.
- **No Automated Abuse Submissions**: FraudTrace will not automatically file takedown notices, submit URLs to abuse feeds (e.g. URLhaus, PhishTank), or trigger external abuse tickets without explicit out-of-band investigator action.
- **Data Minimization**: When querying public threat APIs (such as URLhaus), only the normalized URL string or SHA-256 hash is transmitted. Case descriptions, victim details, investigator notes, and internal database records are strictly withheld.
- **Prompt Injection Defense**: Threat feed descriptions, tags, and reporter notes returned by third-party APIs are treated strictly as untrusted data strings and never evaluated as system prompts or instructions.

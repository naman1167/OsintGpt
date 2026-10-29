---
name: osintgpt-helper-phone-hlr
description: >-
  Global phone number intelligence, E.164 normalization, PhoneInfoga execution,
  telecom carrier & circle identification, HLR lookup, and linked messaging app probes.
  Triggers on: 'phone osint', 'phone lookup', 'phoneinfoga', 'carrier lookup', 'hlr lookup',
  'check phone number', 'phone recon', or when processing MSISDN/phone numbers in OsintGpt.
domain: osint
composable: true
---

# osintgpt-helper-phone-hlr

A phone number is tied directly to government identity verification, SIM registration (in most jurisdictions), telecom roaming networks, and multi-factor authentication systems. In OsintGpt, this skill governs the parsing, validation, carrier resolution, and cross-platform verification of phone selectors.

---

## 1. Phone OSINT Pipeline

```mermaid
flowchart TD
    A["Raw Phone Input (+91 98765-43210)"] --> B["E.164 International Normalization"]
    B --> C["Metadata Extraction (Country, Circle, Line Type)"]
    B --> D["PhoneInfoga Passive Gateway Scan"]
    C & D --> E["Carrier & HLR Network Identification"]
    B --> F["Linked Service Verification"]
    F --> G["WhatsApp Business / Profile API"]
    F --> H["Telegram Lookup Protocol"]
    F --> I["Indian UPI VPA Name Resolution"]
    E & G & H & I --> J["OsintGpt Telemetry Card Output"]
```

---

## 2. E.164 Normalization Standard

Never query raw strings with spaces, dashes, or national prefixes (`0`). Always normalize into strict international **E.164 format**:
- Raw: `09876543210` -> `+919876543210`
- Raw: `(415) 555-2671` -> `+14155552671`

### Python Normalization with `phonenumbers`:
```python
import phonenumbers
from phonenumbers import geocoder, carrier, number_type, PhoneNumberType

def analyze_phone_number(raw_phone: str, default_region="IN") -> dict:
    try:
        parsed = phonenumbers.parse(raw_phone, default_region)
        if not phonenumbers.is_valid_number(parsed):
            return {"valid": False, "error": "Invalid phone number format"}
        
        e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        country = geocoder.description_for_number(parsed, "en")
        op_carrier = carrier.name_for_number(parsed, "en")
        ntype = number_type(parsed)
        
        type_str = "MOBILE"
        if ntype == PhoneNumberType.FIXED_LINE:
            type_str = "LANDLINE"
        elif ntype == PhoneNumberType.VOIP:
            type_str = "VOIP"
            
        return {
            "valid": True,
            "e164": e164,
            "national_format": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL),
            "country_code": parsed.country_code,
            "region": country,
            "carrier": op_carrier or "Unknown / Ported",
            "line_type": type_str
        }
    except Exception as e:
        return {"valid": False, "error": str(e)}
```

---

## 3. PhoneInfoga CLI Integration in OsintGpt

PhoneInfoga queries open search engines, Google dorks, NumVerify, and international telecom prefix registries:

```bash
# Passive number scan without credentials
phoneinfoga scan -n +919876543210
```

---

## 4. Financial & Messaging Gateway Probes

1. **WhatsApp Web Gateway**:
   - `https://wa.me/{e164_digits}` opens the public chat link.
   - If registered, reveals profile photo and status line (unless privacy is set to contacts-only).
2. **Indian UPI VPA Resolution**:
   - Indian mobile numbers are commonly linked to VPAs:
     - `{number}@okaxis`, `{number}@okhdfcbank`, `{number}@okicici` (Google Pay)
     - `{number}@paytm` (Paytm)
     - `{number}@ybl`, `{number}@ibl` (PhonePe)
   - NPCI name-verify APIs resolve the registered account holder's legal name before payment confirmation.
3. **Telegram Link**:
   - `https://t.me/+{e164_digits}` reveals public username if mobile discovery is permitted.

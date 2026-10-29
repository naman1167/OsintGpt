# Phone Intelligence Provider Review

Comprehensive review of investigated phone number validation tools, libraries, and cloud APIs.

---

## 1. Verified Local Adapter

### `python-phonenumbers` / `libphonenumber`
- **What it does**: Parses, validates, and normalizes phone numbers locally. Extracts E.164, national/international formats, country/region, telecom line type, carrier, and timezones.
- **What it does NOT do**: Does not make network requests, does not scrape caller-ID, does not provide subscriber names.
- **Fields Returned**: `e164`, `international`, `national`, `rfc3966`, `country_code`, `region_iso`, `line_type`, `carrier`, `timezones`, `is_valid`, `is_possible`.
- **License / Cost**: Apache-2.0, 100% Free & Self-Hosted.
- **API Key**: None required.
- **Data Sent Externally**: None (100% local processing).
- **Integration Status**: `verified_adapter` (Active by default).

---

## 2. Optional Verified Cloud Adapters (Disabled by Default)

### `Abstract Phone Validation API`
- **What it does**: Cloud API returning format, country, location, carrier, and line type.
- **Fields Returned**: `international`, `national`, `country_name`, `region_iso`, `line_type`, `carrier`, `location`, `is_valid`.
- **Cost / Free Tier**: 250 free requests/month on free tier.
- **API Key**: `ABSTRACT_PHONE_API_KEY` (Environment variable).
- **Data Sent Externally**: Target phone number only.
- **Retention**: Ephemeral processing per Abstract API privacy terms.
- **Confirmation Required**: Yes (Medium risk).
- **Integration Status**: `verified_adapter` (Disabled by default).

### `Numverify API` (APILayer)
- **What it does**: Global phone number validation and numbering metadata JSON API.
- **Fields Returned**: `international`, `local`, `country_name`, `region_iso`, `location`, `line_type`, `carrier`, `is_valid`.
- **Cost / Free Tier**: 100 requests/month on free tier.
- **API Key**: `NUMVERIFY_API_KEY` (Environment variable).
- **Data Sent Externally**: Target phone number only.
- **Confirmation Required**: Yes (Medium risk).
- **Integration Status**: `verified_adapter` (Disabled by default).

### `NumLookupAPI` (EverAPI)
- **What it does**: Number validation, line type, country, and carrier block lookup.
- **Fields Returned**: `international`, `national`, `country_name`, `region_iso`, `location`, `line_type`, `carrier`, `is_valid`.
- **Cost / Free Tier**: 100 requests/month on free tier.
- **API Key**: `NUMLOOKUP_API_KEY` (Environment variable).
- **Data Sent Externally**: Target phone number only.
- **Confirmation Required**: Yes (Medium risk).
- **Integration Status**: `verified_adapter` (Disabled by default).

### `Veriphone API`
- **What it does**: Phone number verification and telecom carrier lookup.
- **Fields Returned**: `international`, `local`, `country_name`, `region_iso`, `country_prefix`, `line_type`, `carrier`, `is_valid`.
- **Cost / Free Tier**: Free tier available (requires API key).
- **API Key**: `VERIPHONE_API_KEY` (Environment variable).
- **Data Sent Externally**: Target phone number only.
- **Confirmation Required**: Yes (Medium risk).
- **Integration Status**: `verified_adapter` (Disabled by default).

---

## 3. Catalogue-Only Research Candidates (Non-Executable)

### `PhoneIntel`
- **Repository**: https://github.com/phoneintel/phoneintel
- **Review**: Open-source script for scanning reputation. Kept `catalogue_only` due to maintenance status and risk of unauthenticated scraping dependencies.

### `Telephone-OSINT Collection`
- **Repository**: https://github.com/The-Osint-Toolbox/Telephone-OSINT
- **Review**: Reference index of external resources. Kept `catalogue_only` as reference documentation.

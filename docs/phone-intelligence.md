# Phone Number Validation & Public Numbering Intelligence

FraudTrace provides a structured framework for parsing, validating, and extracting numbering plan metadata from phone numbers.

---

## 1. Allowed Public Capabilities

- **International Format Normalization**: Converts raw digits to standard E.164 (`+1...`, `+91...`, `+44...`), RFC3966 (`tel:+...`), international, and national formats.
- **Validity & Possibility Checks**: Tests whether a number adheres to the International Telecommunication Union (ITU-T E.164) and national numbering plans.
- **Telecom Line Type Assignment**: Identifies line types when publicly registered (Mobile, Fixed Line, Fixed Line or Mobile, VOIP, Toll-Free, Premium Rate, Shared Cost, UAN, Pager).
- **Country & Geographic Region**: Extracts country codes, ISO 3166-1 alpha-2 codes, and regional dialing descriptions.
- **Original Block Carrier**: Determines the original block carrier allocated to the prefix.
- **Standard Regional Timezones**: Identifies standard timezones associated with the numbering area.

---

## 2. Strict Privacy & Non-Identification Boundaries

FraudTrace enforces strict non-negotiable boundaries on phone intelligence:

1. **Strictly No Subscriber Identity**:
   - Numbering metadata describes telecom routing blocks only.
   - Subscriber names, home addresses, government IDs, bank details, or photos are **never** produced.
2. **No Unofficial Caller-ID Scraping**:
   - Truecaller, GetContact, and leaked contact databases are strictly prohibited.
3. **No Active Probing or Messaging**:
   - Zero OTP generation, zero password-reset probes, zero SMS/call delivery, and zero WhatsApp/Telegram account probing.
4. **No Identity Proof**:
   - Possessing or investigating a phone number is never rendered as proof that a specific individual owns or operates that number.
5. **No Real-Time Geolocation**:
   - Geographic descriptions and timezones reflect national telecom numbering plans, not live device GPS or tower triangulation.

---

## 3. Mandatory Factual Disclaimer

All phone metadata evidence records contain the following limitation note:

> *"Numbering metadata reflects telecom routing and country plan assignments only. Strictly does not prove subscriber name, identity, or physical location."*

# Phone Metadata & Numbering Limitations

FraudTrace supports local phone numbering metadata analysis (`libphonenumber`) while enforcing strict privacy and legal guardrails.

---

## 1. What Phone Analysis Provides

- **E.164 & International Normalization**: Converts raw digits into standard international formats (`+1...`, `+44...`, `+91...`).
- **Country & Region Assignment**: Determines the national numbering plan country code and geographic dialing region.
- **Telecom Line Type**: Identifies the technical allocation category (Mobile, Fixed Line, VOIP, Toll-Free, Premium Rate).
- **Original Network / Carrier Allocation**: Identifies the original block carrier assigned to the number range.

---

## 2. What Phone Analysis Does NOT Provide

- **No Subscriber Identity**: Numbering analysis **never** provides the name, owner, identity, or national ID of the person holding the line.
- **No Physical Location Tracking**: Country and region descriptions reflect national telecom numbering plans, not real-time GPS or device locations.
- **No Unofficial Caller-ID Scraping**: Unofficial Truecaller scraping or leaked contact list databases are strictly prohibited.
- **Porting Ambiguity**: Numbers ported between mobile operators may operate on a different network than the original allocation plan.
- **Programmatic VOIP**: Virtual numbers (e.g. Twilio, Google Voice) can be spun up dynamically without physical SIM verification.

---

## 3. Mandatory Caveat

All phone metadata evidence records contain the following limitation note:

> *"Numbering metadata reflects telecom routing and country plan assignments only. Strictly does not prove subscriber name, identity, or physical location."*

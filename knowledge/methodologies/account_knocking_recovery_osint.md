---
id: methodologies/account-knocking-recovery-osint
title: "Account Knocking & Recovery Mask OSINT Tradecraft"
category: methodologies
clue_type: "email,phone,username"
review_date: "2026-10-04"
version: "1.0"
---

# Account Knocking & Recovery Mask OSINT Tradecraft

Source Attribution: Sinwindie OSINT Guide (*Account Knocking For Fun and OSINT*) & Perimeter Authentication Tradecraft.

## 1. What is Account Knocking?

"Account Knocking" is the investigative technique of querying public account recovery and login initialization endpoints to extract partially redacted contact details (masked emails, masked phone numbers, first names) associated with a target account **without attempting to log in, reset passwords, or trigger security notifications**.

Many major platforms expose disparate fragments of a user's contact information via these recovery endpoints. By cross-correlating fragments across multiple services, an investigator can assemble complete email addresses and phone numbers.

---

## 2. Platform-by-Platform Recovery Surface

### 1. Facebook
- **Input Allowed**: Target's email address or telephone number.
- **Data Yield**:
  - Search by phone number $\implies$ Returns associated email with first character visible. *(Caution: The number of asterisks does NOT match the actual email length).*
  - Search by email $\implies$ Returns partially redacted telephone number showing the **last 2 digits** (e.g. `******89`).
  - **Profile Photo & Display Name**: Facebook returns the associated profile photo and full account name even if privacy settings hide email/phone searches from the general public.

### 2. Twitter / X
- **Input Allowed**: Target's email address, telephone number, or Twitter username.
- **Data Yield**:
  - Returns the **last 2 digits** of the linked telephone number.
  - Returns a partially redacted email address where **the number of asterisks EXACTLY matches the unredacted character count** (e.g., `j*******n@g****.com` indicates a 9-letter username starting with `j` and ending with `n`, hosted on a 5-letter provider starting with `g` such as Gmail).
  - High-precision constraint for confirming candidate email permutations.

### 3. Google / Gmail
- **Input Allowed**: Target's Gmail address or username.
- **Data Yield**:
  - Entering the username on the Google login step (without submitting a password) renders the personalized greeting: `"Hi [First Name]"`.
  - Confirms account existence and establishes the real first name of the registrant.

### 4. Yahoo Mail
- **Input Allowed**: Target's Yahoo email address.
- **Data Yield**:
  - Returns the **first digit of the area code** plus the **last 2 digits** of the phone number.
  - Returns the **first character** and **last 2 characters** of the email address along with the **full email domain**.
  - Provides critical geographic narrowing via the area code lead.

### 5. Apple iCloud
- **Input Allowed**: Target's Apple ID / iCloud email.
- **Data Yield**:
  - Displays the **last 2 digits** of the associated phone number on file.
  - Useful when a target maintains strict operational security on third-party social media but registered an iCloud account.

---

## 3. Correlation Heuristic Matrix

| Discovered Lead | Platform | Yielded Clue | Combined Triangulation |
| :--- | :--- | :--- | :--- |
| `username` | Google | First Name: "John" | Candidate: John Smith |
| `username` | Twitter | Email: `j***s***h@g****.com` (9 chars) + Phone: `**45` | Candidate: `johnsmith@gmail.com` |
| `email` | Yahoo | Phone: Area Code `2**-***-**45` | Area Code 212 / 213 / 214 |
| `email` | Facebook | Name: "John Smith", Photo: avatar.jpg | Matches target's photo and location |

---

## 4. Operational Boundaries & Rules

1. **Passive Inspection Only**: Never submit password reset tokens, SMS dispatch requests, or verification codes.
2. **No Intrusion**: Cease interaction as soon as the masked metadata is displayed in the initial search view.
3. **No Automated Credential Claims**: Record masked indicators as corroborating evidence (`possible_association`), not definitive legal proof.

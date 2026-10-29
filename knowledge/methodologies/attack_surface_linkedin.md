---
id: methodologies/attack-surface-linkedin
title: "Attack Surface & Chaining Playbook: LinkedIn"
category: methodologies
clue_type: "username,linkedin,person"
review_date: "2026-10-04"
version: "1.0"
---

# LinkedIn Attack Surface & Pivot Chaining Playbook

Source Attribution: Sinwindie OSINT Attack Surface Model & Deep LinkedIn OSINT Techniques (Parts I & II).

## 1. Complete Attack Surface Node Map

LinkedIn is the premier OSINT resource for establishing verified professional, educational, and corporate connections:

### Profile & Identity Nodes
- **Vanity URL Slug (`linkedin.com/in/{vanity}`)**: The chosen public username. Often matches personal email addresses or handles across GitHub and Twitter.
- **Member URN / Numeric ID (`urn:li:fsd_profile:ACoAA...`)**: Immutable internal identifier. Preserved across vanity URL changes.
- **Full Legal Name & Pronunciation Audio**: Audio clip of the user pronouncing their name (voice analysis, native dialect, actual spoken name).
- **Headline**: Current role, employer, industry specialization, or job-seeking status (`#OpenToWork`).
- **Location**: Metropolitan area, region, or specific city.
- **Profile Photo & Banner**: Professional headshots (high quality, easily searchable via Google Lens and FaceCheck.ID). Banners often show office buildings, company hackathons, conference badges, or certifications.
- **Contact Info Modal**:
  - Direct email address (frequently corporate or personal Gmail/ProtonMail).
  - Phone number (often mobile or office direct line).
  - Connected websites, GitHub, blogs, Twitter/X handle.
  - Birthday (month and day; sometimes year).
  - Physical address (rare but present for self-employed consultants).

### Career & Professional Nodes
- **Work Experience**:
  - Company names, corporate parentage, subsidiary relationships.
  - Job titles and seniority trajectory.
  - Dates of employment (months and years): Allows pinpointing exact chronological overlaps with other employees or events.
  - Employment type: Full-time, Contract, Part-time, Freelance, Internship.
  - Work location: On-site, Hybrid, Remote (reveals actual residence vs company HQ).
  - Project descriptions: Internal tool names, tech stacks, proprietary software, clients served.
- **Education**:
  - Universities, colleges, high schools attended.
  - Degree, major, field of study, GPA/grades.
  - Attendance years: Pinpoints target's approximate age (e.g. Undergrad 2012-2016 $\implies$ born $\sim 1994$).
  - Student societies, sports teams, fraternities/sororities.
- **Licenses & Certifications**:
  - Credential ID: Direct verification link to certifying bodies (AWS, Cisco, CompTIA, PMP, Bar associations, Medical licenses).
- **Accomplishments & Awards**:
  - Patents, Publications (academic papers, co-authors), Honors & Awards.

### Network, Social & Behavioral Nodes
- **Recommendations (Given & Received)**:
  - Highest-confidence associate network: Endorsements written by bosses, direct reports, clients, and teammates.
  - Validates exact working relationships and personal temperament.
- **Skills & Endorsements**: Peer-endorsed technical and soft skills.
- **Activity & Engagements**:
  - Posts, Articles, Documents shared (whitepapers, presentations with embedded author metadata).
  - Comments on other people's posts: Uncurated opinions, congratulatory messages to coworkers moving to other companies.
  - Likes and Reactions.
- **Groups & Following**: Specialized professional groups, alumni associations.

---

## 2. Evidence-Grounded Pivot Chaining Workflow

1. **Vanity URL & Name Normalization**
   - Extract `vanity_slug`, full name, headline, current employer, and location.
   - Spawn `username` branch on `vanity_slug` across other social networks.

2. **Corporate & Colleague Mapping**
   - Identify current company domain.
   - Run corporate email permutation heuristics (e.g. `first.last@company.com`, `flast@company.com`).
   - Examine "People Also Viewed" and Recommendations to discover direct colleagues.

3. **Chronological & Age Triangulation**
   - Calculate age bracket from high school or undergraduate graduation date.
   - Map career transitions against corporate mergers or known layoffs.

4. **Credential & License Verification**
   - Extract certification numbers and query issuing registries to verify state/country licenses.

---

## 3. Strict Graph Relationship & Safety Rules

- **Allowed Relationships**: `same_exact_username`, `mutual_connection`, `bio_link_pivot`, `links_to`.
- **Prohibited Leaps**: Never assume two people with the same name are identical without matching career dates or geographic verification.

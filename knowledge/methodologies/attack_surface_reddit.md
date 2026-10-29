---
id: methodologies/attack-surface-reddit
title: "Attack Surface & Chaining Playbook: Reddit"
category: methodologies
clue_type: "username,reddit"
review_date: "2026-10-04"
version: "1.0"
---

# Reddit Attack Surface & Pivot Chaining Playbook

Source Attribution: Sinwindie OSINT Attack Surface Model & Deep Reddit OSINT Investigative Guides.

## 1. Complete Attack Surface Node Map

Reddit accounts provide one of the deepest textual and temporal footprints on the internet:

### Profile & Identity Nodes
- **Username (`u/{username}`)**: Main account identifier.
- **Cake Day**: Exact anniversary of account creation (reveals registration date down to the second via JSON API endpoint `reddit.com/user/{username}/about.json`).
- **Post & Comment Karma**: Volume and community reception of activity.
- **Trophy Case**: Badges awarded by Reddit:
  - *Verified Email Trophy*: Confirms account has a verified email address attached.
  - *Years of Service Trophy*: Tenure on the platform.
  - Special Event Trophies (Secret Santa, Place, Reddit Mold, Contributor).
- **Avatar & Snoo Customizer**: Skin tone, hair color, facial hair, glasses, themed outfits (frequently mirrors user's physical self-image).
- **Banner & Profile Photo**: Custom uploaded imagery on modern Reddit profiles.
- **Connected Accounts & Social Links**: Twitter, YouTube, Twitch, Instagram, custom URLs added to user card.
- **About / Bio**: Brief self-summary.

### Community & Moderation Nodes
- **Moderator of Communities (`r/{subreddit}`)**:
  - Subreddits where the user holds moderator privileges.
  - Extremely high investigative value: Local city/town subreddits (`r/brisbane`, `r/pittsburgh`), universities (`r/ucla`), niche hobby groups, or self-created testing subreddits.
- **Subreddit Flairs**: Custom user flair assigned within specific subreddits (e.g. "Software Engineer - 8 YOE", "Austin, TX", "Verified Paramedic"). Discloses verified real-world roles.
- **Public Custom Feeds (Multireddits)**: Curated lists of subreddits grouped by the user.

### Submissions, Comments & Archival Forensics
- **Submissions (Posts)**:
  - Titles, text bodies, questions asked ("How do I fix my 2012 Honda Civic AC in Phoenix?").
  - Submitted image links (`i.redd.it`, Imgur albums). Check Imgur albums for additional unlisted images from the same user.
  - External links submitted (target's own blog, portfolio, or affiliate links).
- **Comments**:
  - Longitudinal self-disclosure: Personal anecdotes, age, medical conditions, pets, marital status, workplace disputes.
  - Writing style: Punctuation habits, slang, regional idioms.
- **Deleted Content & Pushshift / PullPush Archives**:
  - Users frequently delete embarrassing, incriminating, or doxxing comments.
  - Historical comment archives (PullPush.io, Arctic Shift, Wayback Machine) preserve original text prior to author deletion or moderator removal.

---

## 2. Evidence-Grounded Pivot Chaining Workflow

1. **JSON Endpoint & Cake Day Inspection**
   - Query `https://www.reddit.com/user/{username}/about.json`.
   - Extract `created_utc` epoch timestamp, `has_verified_email`, `subreddit.display_name`, and social links.

2. **Moderator & Subreddit Activity Profiling**
   - Enumerate all moderated subreddits. Are any geographically bound (cities, regions, local sports teams)?
   - Cluster top 10 most frequented subreddits by topic (e.g., IT security + Dallas + cycling).

3. **Self-Disclosure Mining (NLP & Dorking)**
   - Search user's comment history for classic self-identification phrasing:
     - `"my wife"`, `"my husband"`, `"my dog"`, `"my boss"`, `"I work at"`, `"I live in"`, `"my car"`, `"years old"`.
   - Search external archives (PullPush/Wayback) for deleted posts.

4. **Image & Imgur Pivot**
   - If target posted Imgur links, extract Imgur album hashes.
   - Inspect album author profiles for additional photos and username reuse.

---

## 3. Strict Graph Relationship & Safety Rules

- **Allowed Relationships**: `same_exact_username`, `same_variant_username`, `bio_link_pivot`, `links_to`.
- **Prohibited Leaps**: Never claim a username mentioned in a Reddit story is the target's actual legal name without external primary source verification.

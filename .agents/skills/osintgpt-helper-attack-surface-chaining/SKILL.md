---
name: osintgpt-helper-attack-surface-chaining
description: >-
  Recursive attack surface mindmap navigation, technical node decomposition, multi-hop lead chaining,
  and cross-platform pivot choreography across 26 platforms (Instagram, Twitter, TikTok, Reddit, LinkedIn,
  GitHub, YouTube, Discord, Snapchat, Mastodon, OpenSea, Skype, Pinterest, Pokémon GO, Gab, Gettr, Tumblr,
  Person, Websites, IP, Dark Web, Image Analysis, Crypto, Phone, Email, Username) based on Sinwindie OSINT methodology.
  Triggers on: 'attack surface', 'pivot chain', 'chain leads', 'sinwindie', 'platform recon', 'multi-hop', 'node pivot',
  or when navigating complex multi-platform intelligence trails in OsintGpt.
domain: osint
composable: true
---

# osintgpt-helper-attack-surface-chaining

Autonomous intelligence investigations succeed or fail based on **pivot chaining**: extracting non-obvious technical nodes from a target's perimeter and using those nodes as launchpads for subsequent inquiries.

This skill equips OsintGpt with the complete 26-platform attack surface model developed by `@Sinwindie`, augmented with autonomous graph reasoning and evidence-grounded chaining logic.

---

## 1. Universal Attack Surface Pivot Graph

```mermaid
flowchart TD
    subgraph SeedSelectors["1. Initial Seed Selectors"]
        U["Username / Handle"]
        E["Email Address"]
        P["Phone Number"]
        D["Domain / Website"]
        I["IP Address"]
        M["Image / Photo"]
        C["Crypto Wallet"]
    end

    subgraph TechnicalDecomposition["2. Technical Node Extraction"]
        Sno["Snowflake ID / Epoch Timestamp"]
        BioL["Bio Links & Aggregators (Linktree/Carrd)"]
        AvH["Avatar Hash & Reverse Image"]
        GitE["Git Commit Author Emails & GPG Keys"]
        SecUid["SecUid / Permanent Numeric UserID"]
        PCode["Snapcode / Bitmoji / Astrological Charms"]
        ExifG["EXIF GPS & Hardware Serial Numbers"]
        CertSub["TLS SAN & Analytics IDs (GA/GTM)"]
    end

    subgraph PlatformClusters["3. Cross-Platform Pivot Chaining"]
        SocMed["Social Networks (IG, Twitter, TikTok, Reddit, LinkedIn)"]
        DevGam["Developer & Gaming (GitHub, Discord, Steam, Spotify)"]
        NicheWeb3["Web3 & Niche (OpenSea, Mastodon, Skype, Pokémon GO)"]
        DarkWeb["Dark Web Marketplaces & Forum Vendors"]
    end

    SeedSelectors --> TechnicalDecomposition
    TechnicalDecomposition --> PlatformClusters
    PlatformClusters --> SeedSelectors
```

---

## 2. Platform Attack Surface Matrix & Pivot Directives

### 2.1 Instagram
- **Key Nodes**: Numeric User ID, Username, Display Name, Full-res Avatar, Bio Links (Linktree/Beacons), Tagged Accounts, Tagged Posts (candids), Location Tags, Story Highlights, Account Recovery Mask (`j***n@g***.com`, `***89`).
- **Pivot Directives**:
  1. Avatar $\implies$ `shared_avatar_hash` $\implies$ Reverse image search for cross-platform matches.
  2. Bio Link $\implies$ Domain OSINT / Link aggregator unshortening.
  3. Recovery Mask $\implies$ Correlate character length and last 2 digits against candidate phone/emails.

### 2.2 Twitter / X
- **Key Nodes**: 64-bit Snowflake ID (exact millisecond creation timestamp via `(id >> 22) + 1288834974657`), Source Label (device/client app e.g. iPhone, Android, TweetDeck, custom API bot), Media Tab, Pinned Tweet, Public Lists (categorization by third parties), Mentions & Replies.
- **Pivot Directives**:
  1. Snowflake ID $\implies$ Calculate exact account age and verify against claimed biography.
  2. Source Label $\implies$ Hardware ecosystem fingerprint (Apple vs Android vs Developer bot).
  3. Historical Renames $\implies$ Query Wayback Machine and Spoonbill for prior screen names.

### 2.3 TikTok
- **Key Nodes**: Permanent SecUid (`MS4wLjAB...`), Author ID, Original Audio Tracks (target's real voice/environment), Video Watermark ID, Linked Instagram/YouTube/Snapchat accounts, Public Liked Videos.
- **Pivot Directives**:
  1. SecUid $\implies$ Anchor target identity across username changes.
  2. Original Sound $\implies$ Inspect all other videos sharing the same recorded audio clip.

### 2.4 Reddit
- **Key Nodes**: Cake Day (exact creation epoch via `/user/{u}/about.json`), Trophy Case (Verified Email, Years of Service), Moderated Subreddits (geographic city subs e.g. `r/melbourne`), User Flairs (verified jobs/credentials), Comment Self-Disclosures (`"my wife"`, `"I work at"`), PullPush/Arctic Shift deleted comment archives.
- **Pivot Directives**:
  1. Moderated Subreddits $\implies$ Pinpoint geographic residence or technical specialization.
  2. Deleted Content Archives $\implies$ Recover scrubbed personal disclosures.

### 2.5 LinkedIn
- **Key Nodes**: Vanity URL slug, Member URN (`urn:li:fsd_profile:...`), Name Pronunciation Audio, Career History (dates, titles, employment types), Education dates (triangulate age), Recommendations Given/Received (closest inner-circle colleagues), Licenses & Certifications (credential verification URLs).
- **Pivot Directives**:
  1. Employer Domain $\implies$ Corporate email permutation generation.
  2. Graduation Year $\implies$ Establish birth year bracket ($\text{GradYear} - 22$).
  3. Recommendations $\implies$ Map reporting hierarchy and verified team members.

### 2.6 GitHub
- **Key Nodes**: Public Push Events API (`/events/public`), Commit author email in raw patches (`.patch`), GPG Public Keys (`/{u}.gpg`), SSH Public Keys (`/{u}.keys`), Personal dotfiles (`.gitconfig`, `.zshrc`), Staged secrets in commit history.
- **Pivot Directives**:
  1. Commit `.patch` $\implies$ Extract non-masked developer email addresses and committer timezone offset.
  2. SSH Public Key $\implies$ Search Shodan/Censys for exposed servers hosting the same authorized key.

### 2.7 Discord
- **Key Nodes**: Snowflake ID (`(id >> 22) + 1420070400000`), Badges (Nitro, HypeSquad, Early Supporter), Connected Accounts (GitHub, Spotify, Steam, Xbox, Reddit, Twitter), Spotify Rich Presence (display name, playlist URLs), Mutual Servers.
- **Pivot Directives**:
  1. Connected Accounts $\implies$ Spawn immediate high-confidence pivots across gaming and developer services.
  2. Spotify Status $\implies$ Harvest personal music taste, playlists, and real names on Spotify.

### 2.8 Snapchat
- **Key Nodes**: Snap Score (activity volume), Bitmoji visual features, Snapcode QR, Charms (Zodiac sign charm + Birthstone charm + Birthday charm = exact birth date calculation), Snap Map (Bitmoji real-time venue, driving speed), Snap Stickers (local temperature, altitude, song title).
- **Pivot Directives**:
  1. Zodiac + Birthstone $\implies$ Reconstruct exact birth month and candidate birthdate.
  2. Temperature & Altitude Stickers $\implies$ Geospatial triangulation against historical weather archives.

### 2.9 YouTube
- **Key Nodes**: Channel ID (`UC...`), Legacy `/user/` or `/c/` URL, Business Inquiries email, Video Descriptions (external social links, Discord invites), Video Transcripts (spoken name disclosures), Video category & equipment setups.

### 2.10 Niche Platforms (Mastodon, OpenSea, Skype, Pinterest, Pokémon GO)
- **Mastodon**: Instance domain reveals ideology/locality; query `lookup?acct={u}` API for verified rel="me" URLs.
- **OpenSea**: Linked Web3 wallet (`0x...`), NFT minting provenance, counterparty transaction history.
- **Skype**: Skype Name (`live:.cid...`), vCard profile directory, linked Microsoft ID.
- **Pinterest**: Board themes ("My Wedding 2025"), board collaborators (fiancé/family), external source URLs of saved pins.
- **Pokémon GO**: 12-digit Friend Code, Buddy Pokémon real-life nicknames, Postcards from Pokéstops and Gyms displaying exact latitude/longitude coordinates of daily routine venues.

---

## 3. Chaining Execution Rules for OsintGpt

1. **Deterministic Branch Grounding**:
   - Every candidate branch MUST be anchored in observed evidence IDs. Never hallucinate a pivot target.
2. **Defensive Edge Labeling**:
   - Use objective relationship types: `snowflake_id_match`, `shared_avatar_hash`, `bio_link_pivot`, `mutual_connection`, `tagged_in_media`, `author_commit_match`.
   - Strictly prohibit automated identity declarations (`same_person`, `confirmed_identity`).
3. **Multi-Hop Budget Management**:
   - Limit exploration to high-yield pivots (max 2-3 branches per cycle) to prevent token exhaustion and rate limits.

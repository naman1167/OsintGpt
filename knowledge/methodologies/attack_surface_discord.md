---
id: methodologies/attack-surface-discord
title: "Attack Surface & Chaining Playbook: Discord"
category: methodologies
clue_type: "username,discord"
review_date: "2026-10-04"
version: "1.0"
---

# Discord Attack Surface & Pivot Chaining Playbook

Source Attribution: Sinwindie OSINT Attack Surface Model & Gaming/Chat Platform Intelligence Tradecraft.

## 1. Complete Attack Surface Node Map

Discord profiles and server footprints provide real-time status indicators, cross-platform verified links, and gaming identities:

### Profile & Identity Nodes
- **Discord Snowflake ID (User ID)**: Fixed 17-19 digit integer.
  - Can be decoded into exact account creation timestamp: `(snowflake >> 22) + 1420070400000` (Discord epoch starting Jan 1, 2015).
  - Permanent identifier across username, nickname, and avatar changes.
- **Username & Discriminator**: Modern unique username (or legacy `user#1234`).
- **Global Display Name & Server Nicknames**: User's preferred screen names. Server nicknames can change per guild.
- **Avatar & Profile Banner**:
  - Global avatar vs per-server avatars (Nitro feature).
  - Animated GIF avatars, custom color themes, banners.
- **About Me / Bio**: Markdown text, custom links, cryptocurrency addresses, alternative aliases.
- **Profile Badges**:
  - *Discord Nitro / Server Booster*: Financial commitment; Booster badges show exact month/year boost began.
  - *HypeSquad House*: Bravery, Brilliance, or Balance (personality quiz response).
  - *Early Supporter*: Account created and subscribed prior to Oct 10, 2018.
  - *Active Developer / Bug Hunter*: Indicates software development background.

### Connected Accounts & Rich Presence (Goldmine for Cross-Platform Pivots)
- **Connected Third-Party Accounts**: Discord allows users to publicly link authenticated accounts:
  - **GitHub**: Directly links developer profile.
  - **Steam / Xbox Live / PlayStation Network / Battle.net**: Reveals gamer tags, friends lists, game libraries.
  - **Spotify**: Displays current track being listened to in real-time, links to Spotify user profile (music playlists, real names).
  - **Twitch / YouTube**: Streamer handles.
  - **Reddit / Twitter / Facebook / TikTok / Crunchyroll**.
- **Rich Presence / Activity Status**:
  - Current game being played, server joined, or character level.
  - Visual Studio Code activity: Shows current programming language and workspace name.

### Server & Community Nodes
- **Mutual Servers**: Guilds shared between the target and the investigator or seed accounts.
- **Roles & Permissions**:
  - Server Owner Crown, Admin, Moderator badges.
  - Custom roles (e.g. "VIP", "Donator", "Staff", "Country/Region Roles" like `US-East`, `EU`, `Asia`).
- **Chat Logs & Messages**:
  - Message content, attachments, custom emojis used.
  - Timestamps and message editing history.
  - Reactions given and received.

---

## 2. Evidence-Grounded Pivot Chaining Workflow

1. **Snowflake ID & Creation Decoding**
   - Obtain user Snowflake ID (right-click user in Developer Mode $\implies$ "Copy User ID").
   - Calculate account creation timestamp.
   - Query Discord lookup databases (Discord.id, DiscordLookup, Top.gg) for cached user profiles.

2. **Connected Accounts Pivot**
   - Inspect profile for linked services: Steam, Spotify, GitHub, Twitter, Reddit.
   - For every linked profile, spawn a corresponding platform branch in the investigation graph.

3. **Spotify Profile & Playlist Intelligence**
   - Click connected Spotify status/link.
   - Extract Spotify display name, public playlists, and collaborator profiles.

4. **Server Guild Crawling (Context Permitting)**
   - Identify public servers the user frequents via public bot databases or search engines.
   - Search messages from `from:{user_id}` in public servers for self-disclosures and past aliases.

---

## 3. Strict Graph Relationship & Safety Rules

- **Allowed Relationships**: `same_exact_username`, `snowflake_id_match`, `bio_link_pivot`, `links_to`.
- **Prohibited Leaps**: Do not assume that sharing a Discord server implies personal acquaintance with other server members.

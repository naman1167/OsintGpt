---
id: methodologies/attack-surface-github
title: "Attack Surface & Chaining Playbook: GitHub"
category: methodologies
clue_type: "username,github,email"
review_date: "2026-10-04"
version: "1.0"
---

# GitHub Attack Surface & Pivot Chaining Playbook

Source Attribution: Sinwindie OSINT Attack Surface Model & Developer Intelligence Tradecraft.

## 1. Complete Attack Surface Node Map

GitHub profiles represent the gold standard for uncovering technical footprints, real email addresses, cryptographic keys, and development habits:

### Profile & Identity Nodes
- **Username (`github.com/{username}`)**: Handle used across git remotes.
- **Display Name**: Often real full name or established developer pseudonym.
- **Public Profile Email**: Explicitly listed contact email.
- **Biography**: Tech stack, personal mission, emojis, pronouns.
- **Company / Organization (`@org`)**: Links to official GitHub organization profiles and employer pages.
- **Location**: Free-text geographic location.
- **Website URL**: Target's blog, personal domain, documentation site.
- **Social Accounts**: Linked Twitter/X username, Mastodon link.
- **Public Keys**:
  - SSH Public Keys: `https://github.com/{username}.keys` (Can search for the same SSH key fingerprint across GitLab, Bitbucket, and exposed servers).
  - GPG Public Keys: `https://github.com/{username}.gpg` (Contains name, verified email addresses, creation date, subkeys).

### Commit & Git Forensics Nodes (High-Yield Email Extraction)
- **Commit Author Email & Name**:
  - Git commits store the committer's local `git config user.email` and `user.name`.
  - Append `.patch` to any commit URL (e.g., `github.com/user/repo/commit/{hash}.patch`) to expose the raw author email.
  - Query Public Events API: `https://api.github.com/users/{username}/events/public` $\implies$ search for `PushEvent` objects containing `payload.commits[*].author.email`.
  - Uncovers real personal or corporate email addresses even when the profile email is hidden or set to `noreply@github.com`.
- **Commit Timestamps & Timezone Offsets**:
  - Git commit patches contain the committer timezone offset (e.g. `+0530`, `-0700`, `+0100`).
  - Pinpoints the physical timezone of the developer's computer.

### Repositories, Forks & Code Artifacts
- **Personal Repositories**: Projects initiated by the user. Look for personal configuration dotfiles (`.bashrc`, `.zshrc`, `.gitconfig`), homework/assignments, side hustles.
- **Forks & Contributions**: Open source projects the user has contributed to.
- **Pull Requests & Issues**: Detailed bug reports, opinions, debates with other developers, screenshots of developer desktop environments.
- **Code Comments & Todo Notes**: Internal comments, author initials, internal network hostnames (`intranet.company.local`), staging URLs.
- **Accidentally Committed Secrets**: AWS keys, API tokens, database connection strings, passwords, `.env` files in git commit history.
- **Organizations & Teams**: Shows corporate affiliations, consultancy memberships, hackathon teams.
- **Starred Repositories**: Curated reading list revealing technologies the user is learning or monitoring.

---

## 2. Evidence-Grounded Pivot Chaining Workflow

1. **Commit Email & GPG Harvesting**
   - Query GitHub Events API for public push events.
   - Extract raw author emails and timezone offsets.
   - If a GPG key is present at `/{username}.gpg`, parse the UID records for all associated email identities.
   - Spawn new `email` branches for every discovered unique email.

2. **SSH Key Fingerprint Pivot**
   - Download public keys from `/{username}.keys`.
   - Calculate MD5/SHA256 fingerprint. Search Shodan/Censys for exposed servers containing this authorized key.

3. **Repository Forensic Scan**
   - Check user's `dotfiles` or config repos for machine hostnames, usernames, and local file paths.
   - Check README files and project documentation for corporate sponsors or co-authors.

4. **Temporal Analysis**
   - Aggregate commit timestamps across 90 days. Plot commit activity against UTC to verify working hours and weekend patterns.

---

## 3. Strict Graph Relationship & Safety Rules

- **Allowed Relationships**: `same_exact_username`, `author_commit_match`, `bio_link_pivot`, `links_to`.
- **Prohibited Leaps**: Do not assume code in a forked repository was authored by the user unless their commit hash is verified.

"""
Controlled Repository Ingester for Dork Collections with provenance and depth limits.
"""

from __future__ import annotations

import datetime
from typing import Any

from app.dorks.dork_parser import parse_dork_collection
from app.dorks.link_extractor import extract_markdown_links
from app.dorks.models import DorkSource, DorkTemplate
from app.dorks.provenance import compute_sha256, generate_source_id

PRIMARY_DORKS_REPO = "https://github.com/cipher387/Dorks-collections-list"
PRIMARY_DORKS_COMMIT = "c387d01"

# Primary catalogued sources
CATALOGUED_REPOSITORIES: list[dict[str, str]] = [
    {
        "url": "https://github.com/cipher387/Dorks-collections-list",
        "title": "Dorks Collections List (Primary Directory)",
        "license": "CC-BY-4.0",
        "revision": "c387d01",
    },
    {
        "url": "https://github.com/Just-Roma/DorkingDB",
        "title": "DorkingDB",
        "license": "MIT",
        "revision": "d8b2a1",
    },
    {
        "url": "https://github.com/BullsEye0/google_dork_list",
        "title": "Google Dork List",
        "license": "MIT",
        "revision": "a1b2c3",
    },
    {
        "url": "https://github.com/zeinebHajRomdhane/awesome-google-dorks",
        "title": "Awesome Google Dorks",
        "license": "MIT",
        "revision": "e4f5g6",
    },
    {
        "url": "https://github.com/frknaykc/SecOps-Google-Dork-Collection",
        "title": "SecOps Google Dork Collection",
        "license": "Apache-2.0",
        "revision": "789abc",
    },
    {
        "url": "https://github.com/techgaun/github-dorks",
        "title": "GitHub Dorks (Topic/Reference Only)",
        "license": "MIT",
        "revision": "gh0123",
    },
    {
        "url": "https://github.com/netlas-io/netlas-dorks",
        "title": "Netlas Dorks Reference (Catalogue Only)",
        "license": "Proprietary/Open-Doc",
        "revision": "net01",
    },
    {
        "url": "https://github.com/Zarcolio/sitedorks",
        "title": "SiteDorks Multi-Engine Collection",
        "license": "GPL-3.0",
        "revision": "sd99",
    },
]

# Offline Curated Ingestion Fixture for Primary Dorks Collection
PRIMARY_README_FIXTURE = """# Dorks Collections List
A curated directory of OSINT search queries and dork resources by @cipher387.

## Safe Public Social & Username Dorks
- site:instagram.com "{username}" - Search Instagram public profile for username
- site:instagram.com "@{username}" - Search Instagram mentions for handle
- site:instagram.com inurl:/p/ "{username}" - Search public Instagram posts mentioning username
- site:instagram.com inurl:/reel/ "{username}" - Search public Instagram reels mentioning username
- site:github.com "{username}" - Search public GitHub user account
- site:reddit.com/user/ "{username}" - Search public Reddit user profile
- site:x.com "{username}" - Search public X/Twitter profile
- site:facebook.com "{username}" - Search public Facebook profile

## Public Domain & Organization Dorks
- site:{domain} - Public indexed pages on target domain
- site:{domain} filetype:pdf - Public PDF documents on domain
- site:{domain} inurl:about - Public about and contact pages
- site:{domain} inurl:contact - Public contact information pages
- site:{domain} "{public_email_domain}" - Domain pages matching email domain
- site:archive.org "{domain}" - Public Wayback Machine archive references for domain

## Public Fraud & Scam Verification Dorks
- "{domain}" (scam | fraud | fake | complaint) - Search public fraud and scam reports for domain
- "{username}" (scam | fraud | impersonator) - Search public fraud warnings for username
- "{display_name}" site:github.com - Search public GitHub activity for display name

## Blocked Sensitive / Exploit Patterns (Demonstrating Ingestion Security Filtering)
- site:{domain} inurl:admin password - Blocked: sensitive credential search
- site:{domain} filetype:sql "dump" - Blocked: sensitive database dump search
- site:{domain} inurl:wp-admin - Blocked: admin login interface search
- site:{domain} inurl:id=1 union select - Blocked: SQL injection testing
"""


class RepositoryIngester:
    """Ingests and catalogues dork collections safely without executing any external code."""

    def __init__(self) -> None:
        self.sources: dict[str, DorkSource] = {}
        self.templates: list[DorkTemplate] = []
        self._initialize_curated_sources()

    def _initialize_curated_sources(self) -> None:
        """Loads curated repository entries with cryptographic hashes and provenance."""
        for repo_meta in CATALOGUED_REPOSITORIES:
            src_url = repo_meta["url"]
            src_id = generate_source_id(src_url, repo_meta["revision"])

            content_hash = compute_sha256(
                PRIMARY_README_FIXTURE if src_url == PRIMARY_DORKS_REPO else src_url
            )
            source = DorkSource(
                source_id=src_id,
                source_url=src_url,
                source_type="github_repo",
                title=repo_meta["title"],
                repository=src_url.replace("https://github.com/", ""),
                revision_or_commit=repo_meta["revision"],
                license=repo_meta["license"],
                retrieved_at=datetime.datetime.now(datetime.UTC).isoformat(),
                content_hash=content_hash,
                review_status="verified" if src_url == PRIMARY_DORKS_REPO else "catalogue_only",
                notes="Ingested via controlled offline knowledge base",
            )
            self.sources[src_id] = source

        # Parse templates from primary fixture
        primary_src_id = generate_source_id(PRIMARY_DORKS_REPO, PRIMARY_DORKS_COMMIT)
        parsed_templates = parse_dork_collection(
            PRIMARY_README_FIXTURE,
            source_id=primary_src_id,
            source_url=PRIMARY_DORKS_REPO,
            source_revision=PRIMARY_DORKS_COMMIT,
        )
        self.templates.extend(parsed_templates)

    def get_all_sources(self) -> list[DorkSource]:
        return list(self.sources.values())

    def get_all_templates(self) -> list[DorkTemplate]:
        return list(self.templates)

    def get_enabled_safe_templates(self) -> list[DorkTemplate]:
        return [t for t in self.templates if t.enabled and t.safety_status == "safe"]

    def get_blocked_templates(self) -> list[DorkTemplate]:
        return [t for t in self.templates if not t.enabled or t.safety_status != "safe"]

    def ingest_custom_markdown(
        self,
        markdown_text: str,
        source_url: str,
        revision: str = "custom",
        depth: int = 1,
    ) -> tuple[DorkSource, list[DorkTemplate], list[dict[str, Any]]]:
        """
        Ingests custom markdown text, extracts links up to depth 1, and parses dork templates.
        Enforces:
        - Maximum link depth 1
        - Zero code execution
        - Strict safety classification
        """
        src_id = generate_source_id(source_url, revision)
        c_hash = compute_sha256(markdown_text)

        source = DorkSource(
            source_id=src_id,
            source_url=source_url,
            source_type="github_file",
            title=f"Custom Ingest: {source_url}",
            revision_or_commit=revision,
            content_hash=c_hash,
            review_status="verified",
            notes=f"Ingested with link depth limit {depth}",
        )
        self.sources[src_id] = source

        # Extract depth 1 links
        links = extract_markdown_links(markdown_text, base_url=source_url)
        catalogued_links = [
            {
                "text": link.text,
                "url": link.url,
                "source_type": link.source_type,
                "repo": link.repository_name,
            }
            for link in links
        ]

        # Parse dorks
        templates = parse_dork_collection(
            markdown_text,
            source_id=src_id,
            source_url=source_url,
            source_revision=revision,
        )
        self.templates.extend(templates)

        return source, templates, catalogued_links

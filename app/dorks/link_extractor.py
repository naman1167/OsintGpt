"""
Markdown and resource link extractor with strict URL sanitization and depth bounds.
"""

from __future__ import annotations

import re
import urllib.parse
from typing import NamedTuple

from app.dorks.models import DorkSourceType


class ExtractedLink(NamedTuple):
    text: str
    url: str
    source_type: DorkSourceType
    repository_name: str | None


# Regex patterns for markdown links and bare URLs
MARKDOWN_LINK_REGEX = re.compile(r"\[([^\]]+)\]\((https?://[^\s\)]+)\)")
BARE_URL_REGEX = re.compile(r"(?<!\()(https?://[^\s<>\"'{}|\\^`]+)")
GITHUB_REPO_REGEX = re.compile(r"^https?://github\.com/([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)(?:/?|$)")
GITHUB_FILE_REGEX = re.compile(
    r"^https?://github\.com/([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)/(?:blob|raw)/([^\s]+)"
)


def classify_link_type(url: str) -> tuple[DorkSourceType, str | None]:
    """Classifies a URL into a DorkSourceType and extracts repo name if applicable."""
    parsed = urllib.parse.urlparse(url)
    netloc = parsed.netloc.lower()

    if "github.com" in netloc:
        file_match = GITHUB_FILE_REGEX.match(url)
        if file_match:
            return "github_file", file_match.group(1)
        repo_match = GITHUB_REPO_REGEX.match(url)
        if repo_match:
            return "github_repo", repo_match.group(1)
        return "github_repo", None

    if any(k in netloc for k in ("google.com", "bing.com", "yandex.com", "duckduckgo.com")):
        return "search_engine_reference", None

    if any(k in url.lower() for k in ("docs.", "documentation", "guide", "wiki")):
        return "official_documentation", None

    if any(k in netloc for k in ("medium.com", "dev.to", "substack.com", "blog")):
        return "article", None

    return "article", None


def extract_markdown_links(
    markdown_content: str,
    base_url: str = "",
    max_links: int = 150,
) -> list[ExtractedLink]:
    """
    Extracts all HTTP/HTTPS links from Markdown text.
    Filters out non-HTTP schemes, mailto, javascript, anchor links, etc.
    """
    results: list[ExtractedLink] = []
    seen_urls: set[str] = set()

    for match in MARKDOWN_LINK_REGEX.finditer(markdown_content):
        text = match.group(1).strip()
        url = match.group(2).strip()

        # Sanitize and resolve
        if not url.startswith(("http://", "https://")):
            if base_url and url.startswith("/"):
                url = urllib.parse.urljoin(base_url, url)
            else:
                continue

        clean_url = url.split("#")[0].rstrip("/")
        if clean_url in seen_urls:
            continue
        seen_urls.add(clean_url)

        src_type, repo_name = classify_link_type(clean_url)
        results.append(
            ExtractedLink(
                text=text,
                url=clean_url,
                source_type=src_type,
                repository_name=repo_name,
            )
        )
        if len(results) >= max_links:
            break

    return results

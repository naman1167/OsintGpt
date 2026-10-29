"""
GitHub Deep Commit & Repository Reconnaissance Adapter.

Performs forensic deep-dive into public GitHub profiles:
1. Extracts developer real name, company, location, blog/portfolio, and bio.
2. Crawls public git repository commits to uncover:
   - Unmasked commit author emails (often reveals university or corporate addresses)
   - Commit author display names
   - Primary programming languages & tech stack
3. Feeds newly discovered real names and email addresses back into OsintGpt's
   recursive chaining pipeline.

SAFETY:
- 100% passive query against GitHub public REST API (read-only).
- Zero login or token manipulation.
- Treats git commit logs as public Open Source Intelligence (OSINT).
"""

from __future__ import annotations

import datetime
import json
import logging
import re
from typing import Any
from urllib.parse import urlparse

import httpx

from app.tools.adapters.cache import (
    get_osint_cached_response,
    log_osint_usage,
    set_osint_cached_response,
)
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

logger = logging.getLogger(__name__)

_DISCLAIMER = (
    "GitHub developer metadata and commit author emails are harvested exclusively "
    "from publicly accessible git repositories and commit logs. "
    "Investigative leads require human verification."
)

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "application/vnd.github.v3+json",
}


class GitHubCommitReconAdapter(OSINTToolProvider):
    """Deep GitHub profiling & public git commit author email forensics."""

    metadata = OSINTToolMetadata(
        name="github_commit_recon",
        display_name="GitHub Deep Commit & Repository Recon",
        description="Extract real developer name, institutional/corporate commit emails, and tech stack from public GitHub repos.",
        supported_inputs=["username"],
        risk_level="low",
        requires_network=True,
        required_api_keys=[],
        rate_limit_per_minute=30,
        default_cache_ttl=3600,
        terms_url="https://docs.github.com/en/rest",
        privacy_notes="Queries public GitHub REST API endpoints without authentication.",
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        username = tool_input.value.strip().lstrip("@")
        if "/" in username:
            username = username.split("/")[-1].strip()

        if not username:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=tool_input.value,
                error_message="Username cannot be empty.",
                disclaimer=_DISCLAIMER,
            )

        cache_key = f"github_deep:{username.lower()}"
        cached = get_osint_cached_response(cache_key, self.metadata.default_cache_ttl)

        if cached is not None:
            data = cached
        else:
            data = await self._crawl_github_profile(username)
            set_osint_cached_response(cache_key, self.metadata.name, data)
            log_osint_usage(self.metadata.name)

        if not data.get("exists"):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="no_results",
                input_type=tool_input.input_type,
                input_value=username,
                evidence_items=[],
                disclaimer=_DISCLAIMER,
            )

        evidence_items: list[OSINTEvidenceData] = []
        profile = data.get("profile", {})
        repos = data.get("repos", [])
        commit_authors = data.get("commit_authors", [])

        # 1. Profile Evidence Item
        real_name = profile.get("name")
        bio = profile.get("bio")
        location = profile.get("location")
        blog = profile.get("blog")
        company = profile.get("company")
        repo_count = profile.get("public_repos", 0)

        profile_snip = (
            f"GitHub developer @{username}. "
            f"Name: {real_name or 'N/A'} | Location: {location or 'N/A'} | "
            f"Company: {company or 'N/A'} | Website: {blog or 'N/A'} | "
            f"Public Repos: {repo_count}."
        )

        evidence_items.append(
            OSINTEvidenceData(
                source_type="github_profile",
                source_domain="github.com",
                source_url=f"https://github.com/{username}",
                title=f"GitHub Developer Profile: @{username}" + (f" ({real_name})" if real_name else ""),
                snippet_or_excerpt=profile_snip,
                confidence="high",
                raw_data_json=json.dumps({
                    "username": username,
                    "name": real_name,
                    "bio": bio,
                    "location": location,
                    "blog": blog,
                    "company": company,
                    "public_repos": repo_count,
                    "created_at": profile.get("created_at"),
                }),
                collected_at=datetime.datetime.now(datetime.UTC),
            )
        )

        # 2. Commit Author Emails Evidence Items (The Critical Pivot)
        for ca in commit_authors:
            c_name = ca.get("name") or real_name or username
            c_email = ca.get("email")
            c_repo = ca.get("repo")
            c_date = ca.get("date")

            domain = c_email.split("@")[-1] if c_email and "@" in c_email else ""
            is_edu_or_org = any(domain.endswith(sfx) for sfx in [".edu", ".ca", ".ac.in", ".ac.uk", ".org", ".io"]) or ("cmail." in domain)

            notes = f"Harvested from public git commits in repository '{c_repo}'"
            if is_edu_or_org:
                notes += f" [INSTITUTIONAL/CORP DOMAIN: {domain}]"

            evidence_items.append(
                OSINTEvidenceData(
                    source_type="git_commit_lead",
                    source_domain="github.com",
                    source_url=f"https://github.com/{username}/{c_repo}",
                    title=f"Git Commit Author Lead: {c_name} <{c_email}>",
                    snippet_or_excerpt=f"Author: {c_name} | Email: {c_email} | Repo: {c_repo} | Commit Date: {c_date} | {notes}",
                    confidence="high",
                    raw_data_json=json.dumps({
                        "username": username,
                        "display_name": c_name,
                        "name": c_name,
                        "email": c_email,
                        "repo": c_repo,
                        "date": c_date,
                        "domain": domain,
                        "is_institutional": is_edu_or_org,
                    }),
                    collected_at=datetime.datetime.now(datetime.UTC),
                )
            )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status="success",
            input_type=tool_input.input_type,
            input_value=username,
            evidence_items=evidence_items,
            disclaimer=_DISCLAIMER,
        )

    async def _crawl_github_profile(self, username: str) -> dict[str, Any]:
        """Crawl profile info, public repos, and git commit author emails."""
        result: dict[str, Any] = {
            "exists": False,
            "profile": {},
            "repos": [],
            "commit_authors": [],
        }

        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            try:
                # 1. User Profile
                user_res = await client.get(f"https://api.github.com/users/{username}", headers=_HEADERS)
                if user_res.status_code != 200:
                    return result

                result["exists"] = True
                user_data = user_res.json()
                result["profile"] = user_data

                # 2. Repositories
                repos_res = await client.get(
                    f"https://api.github.com/users/{username}/repos?per_page=10&sort=updated",
                    headers=_HEADERS,
                )
                if repos_res.status_code == 200:
                    repos_data = repos_res.json()
                    result["repos"] = repos_data

                    # 3. Commit Logs Forensics (Sample top 4 non-fork repos)
                    non_forks = [r for r in repos_data if not r.get("fork")]
                    target_repos = non_forks[:4] if non_forks else repos_data[:2]

                    seen_emails: set[str] = set()
                    for r in target_repos:
                        repo_name = r.get("name")
                        if not repo_name:
                            continue

                        commits_url = f"https://api.github.com/repos/{username}/{repo_name}/commits?per_page=6"
                        commits_res = await client.get(commits_url, headers=_HEADERS)
                        if commits_res.status_code == 200:
                            commits = commits_res.json()
                            for c in commits:
                                commit_obj = c.get("commit", {})
                                author_obj = commit_obj.get("author", {})
                                a_name = author_obj.get("name")
                                a_email = author_obj.get("email", "").lower().strip()
                                a_date = author_obj.get("date", "")[:10]

                                if a_email and "noreply" not in a_email and a_email not in seen_emails:
                                    seen_emails.add(a_email)
                                    result["commit_authors"].append({
                                        "name": a_name,
                                        "email": a_email,
                                        "repo": repo_name,
                                        "date": a_date,
                                    })
            except Exception as e:
                logger.warning("GitHub deep crawl failed for @%s: %s", username, e)

        return result

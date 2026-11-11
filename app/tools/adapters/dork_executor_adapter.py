"""
Real-Time Dork Executor & Deep Web Scraper Adapter.

Executes targeted OSINT dork queries through search engine syndication (ddgs/DDG)
and autonomously SCRAPES the resulting web pages to extract real names, bios,
emails, phone numbers, and cross-platform profile links.

SAFETY & POLICY COMPLIANCE:
- 100% passive public web search and read-only page inspection.
- Zero credential usage, zero form submissions, zero login bypass.
- Strict size and timeout limits on fetched web pages.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import urllib.parse
from typing import Any

import httpx
from bs4 import BeautifulSoup
from ddgs import DDGS

from app.dorks.dork_safety import check_sensitive_keywords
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
    "Search results and scraped web data reflect public index references only. "
    "They do not confirm ownership, identity, or legal liability. Treat all findings as unverified leads."
)

_MAX_QUERIES = 4
_MAX_RESULTS_PER_QUERY = 5
_MAX_SCRAPE_PAGES = 4

_EMAIL_REGEX = re.compile(r"\b[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+\b")
_PHONE_REGEX = re.compile(r"(?:\+?91[\s-]?)?[6-9]\d{9}\b|\+\d{1,3}[\s-]?\d{6,12}\b")
_SOCIAL_DOMAINS = [
    "instagram.com", "twitter.com", "x.com", "linkedin.com", "github.com",
    "reddit.com", "facebook.com", "youtube.com", "t.me", "telegram.me",
    "pinterest.com", "twitch.tv", "tiktok.com"
]


def _build_dork_queries(target: str) -> list[dict[str, str]]:
    """Builds targeted dork queries for usernames, phone numbers, or emails."""
    u = target.strip()
    digits_only = "".join(c for c in u if c.isdigit())

    # If phone number (e.g. +919968874212 or 9968874212)
    if len(digits_only) >= 7 and (u.startswith("+") or len(digits_only) >= 10):
        clean_10 = digits_only[-10:] if len(digits_only) >= 10 else digits_only
        return [
            {
                "query": f'"{clean_10}" OR "{u}" scam OR fraud OR spam OR complaint',
                "label": f"Reputation and fraud complaints for {u}",
            },
            {
                "query": f'"{clean_10}" site:facebook.com OR site:twitter.com OR site:linkedin.com',
                "label": f"Social media presence for phone {u}",
            },
            {
                "query": f'"{clean_10}" OR "{u}" contact OR office OR directory',
                "label": f"Directory and public business citations for {u}",
            },
        ]

    # If email or UPI
    if "@" in u:
        handle = u.split("@")[0]
        if "." not in u.split("@")[-1]:
            # UPI VPA
            return [
                {"query": f'"{u}" scam OR fraud OR complaint OR police', "label": f"Reputation complaints for UPI {u}"},
                {"query": f'"{u}" payment OR transfer OR gpay OR phonepe', "label": f"Payment citations for UPI {u}"},
                {"query": f'"{handle}" site:twitter.com OR site:t.me OR site:instagram.com', "label": f"Social presence for handle '{handle}'"},
            ]
        else:
            # Email address
            return [
                {"query": f'"{u}" pastebin OR leak OR breach OR dump', "label": f"Breach and dump mentions for {u}"},
                {"query": f'"{u}" OR "{handle}" site:github.com OR site:linkedin.com', "label": f"Developer and professional profiles for {u}"},
                {"query": f'"{handle}" email OR contact OR telegram', "label": f"Contact info mentions for email handle '{handle}'"},
            ]

    # Standard username / handle
    return [
        {
            "query": f'"{u}" site:instagram.com OR site:reddit.com OR site:github.com OR site:twitter.com',
            "label": f"Social platform indexed mentions of @{u}",
        },
        {
            "query": f'"{u}"',
            "label": f"Broad public search index mentions of '{u}'",
        },
        {
            "query": f'site:linkedin.com/in/ "{u}"',
            "label": f"LinkedIn profile mentions for '{u}'",
        },
        {
            "query": f'"{u}" email OR contact OR telegram OR discord',
            "label": f"Contact info mentions for @{u}",
        },
    ]


async def _scrape_page_intelligence(url: str, client: httpx.AsyncClient) -> dict[str, Any]:
    """
    Fetches a public web page and extracts real names, bios, emails, phone numbers,
    and cross-platform social links.
    """
    scraped_info: dict[str, Any] = {
        "title": "",
        "bio": "",
        "emails": [],
        "phones": [],
        "social_links": [],
    }

    # Skip heavy binaries or non-HTML targets
    if any(url.lower().endswith(ext) for ext in [".pdf", ".zip", ".exe", ".jpg", ".png", ".mp4"]):
        return scraped_info

    try:
        resp = await client.get(url, timeout=7.0)
        if resp.status_code != 200:
            return scraped_info

        content_type = resp.headers.get("content-type", "")
        if "text/html" not in content_type and "application/xhtml" not in content_type:
            return scraped_info

        html_text = resp.text[:150000]  # Cap at 150KB to preserve memory
        soup = BeautifulSoup(html_text, "html.parser")

        # 1. Title / Persona
        title_tag = soup.find("title")
        if title_tag and title_tag.string:
            scraped_info["title"] = title_tag.string.strip()

        # 2. Bio / Description
        desc_meta = (
            soup.find("meta", attrs={"name": "description"})
            or soup.find("meta", attrs={"property": "og:description"})
            or soup.find("meta", attrs={"name": "twitter:description"})
        )
        if desc_meta and desc_meta.get("content"):
            scraped_info["bio"] = str(desc_meta["content"]).strip()[:350]

        # 3. Emails
        emails_found = set(_EMAIL_REGEX.findall(html_text))
        # Filter out common false positives
        valid_emails = [
            e for e in emails_found
            if not any(ign in e.lower() for ign in ["example.com", "domain.com", "schema.org", "sentry.io", "w3.org", ".png", ".jpg"])
        ]
        scraped_info["emails"] = list(valid_emails)[:3]

        # 4. Phone Numbers
        phones_found = set(_PHONE_REGEX.findall(html_text))
        scraped_info["phones"] = list(phones_found)[:2]

        # 5. Cross-Platform Social Links
        social_links = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            for dom in _SOCIAL_DOMAINS:
                if dom in href and href.startswith("http"):
                    social_links.add(href)
                    break
            if len(social_links) >= 5:
                break
        scraped_info["social_links"] = list(social_links)

    except Exception as exc:
        logger.debug("[dork_scraper] Page scrape error for %s: %s", url, exc)

    return scraped_info


class DorkExecutorAdapter(OSINTToolProvider):
    """
    Executes real OSINT dork queries via DuckDuckGo Search syndication (DDGS)
    and autonomously scrapes found pages to extract bio, contact info, and social links.
    """

    metadata = OSINTToolMetadata(
        name="dork_executor",
        display_name="Real-Time Dork Executor & Deep Web Scraper",
        description=(
            "Executes curated OSINT dork queries across public search indexes and "
            "autonomously scrapes resulting web pages to extract bios, emails, phone numbers, "
            "and cross-platform links without API keys."
        ),
        supported_inputs=["username", "display_name", "domain", "email", "phone"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=15,
        default_cache_ttl=3600,
        terms_url="https://duckduckgo.com/terms",
        privacy_notes="Passive search engine syndication and read-only public HTML inspection.",
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raw_val = tool_input.value.strip()

        violations = check_sensitive_keywords(raw_val)
        if violations:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="blocked",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message=f"Query blocked — sensitive keywords detected: {', '.join(violations)}",
                disclaimer=_DISCLAIMER,
            )

        cache_key = f"dork_scrape:{hashlib.sha256(raw_val.lower().encode()).hexdigest()[:16]}"
        cached = get_osint_cached_response(cache_key, self.metadata.default_cache_ttl)
        if cached and "evidence_items" in cached:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="success",
                input_type=tool_input.input_type,
                input_value=raw_val,
                cached=True,
                evidence_items=[OSINTEvidenceData(**item) for item in cached["evidence_items"]],
                disclaimer=_DISCLAIMER,
            )

        log_osint_usage(self.metadata.name)

        queries = _build_dork_queries(raw_val)[:_MAX_QUERIES]
        raw_results: list[dict[str, str]] = []
        seen_urls: set[str] = set()

        def _run_ddgs_sync() -> list[dict[str, str]]:
            found_items: list[dict[str, str]] = []
            try:
                with DDGS() as ddgs:
                    for q in queries:
                        query_str = q["query"]
                        try:
                            res_list = list(ddgs.text(query_str, max_results=_MAX_RESULTS_PER_QUERY))
                            for r in res_list:
                                href = r.get("href") or ""
                                if not href.startswith("http") or "duckduckgo.com" in href:
                                    continue
                                if href in seen_urls:
                                    continue
                                seen_urls.add(href)
                                domain = urllib.parse.urlparse(href).netloc
                                found_items.append({
                                    "url": href,
                                    "title": r.get("title") or domain,
                                    "snippet": r.get("body") or "",
                                    "domain": domain,
                                    "label": q["label"],
                                })
                        except Exception as q_err:
                            logger.debug("[dork_executor] DDGS query error for %s: %s", query_str, q_err)
            except Exception as e:
                logger.warning("[dork_executor] DDGS instance error: %s", e)
            return found_items

        loop = asyncio.get_running_loop()
        try:
            raw_results = await asyncio.wait_for(
                loop.run_in_executor(None, _run_ddgs_sync),
                timeout=9.0,
            )
        except asyncio.TimeoutError:
            raw_results = []

        if not raw_results:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="partial",
                input_type=tool_input.input_type,
                input_value=raw_val,
                error_message=f"No indexed search results found for query patterns targeting '{raw_val}'.",
                evidence_items=[],
                disclaimer=_DISCLAIMER,
            )

        evidence_items: list[OSINTEvidenceData] = []

        # Perform concurrent live web scraping on top candidate pages
        async with httpx.AsyncClient(
            headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"},
            follow_redirects=True,
        ) as scraper_client:
            top_results = raw_results[:_MAX_SCRAPE_PAGES]
            scraped_list = await asyncio.gather(
                *(_scrape_page_intelligence(res["url"], scraper_client) for res in top_results),
                return_exceptions=True,
            )
            for res, scraped_res in zip(top_results, scraped_list):
                url = res["url"]
                scraped_data = scraped_res if isinstance(scraped_res, dict) else {}

                extracted_notes = []
                if scraped_data.get("bio"):
                    extracted_notes.append(f"Bio/Summary: {scraped_data['bio']}")
                if scraped_data.get("emails"):
                    extracted_notes.append(f"Emails found: {', '.join(scraped_data['emails'])}")
                if scraped_data.get("phones"):
                    extracted_notes.append(f"Phones found: {', '.join(scraped_data['phones'])}")
                if scraped_data.get("social_links"):
                    extracted_notes.append(f"Linked socials: {', '.join(scraped_data['social_links'][:3])}")

                combined_snippet = res["snippet"]
                if extracted_notes:
                    combined_snippet += " | [Web Scraped Insights] " + " • ".join(extracted_notes)

                ev_data = OSINTEvidenceData(
                    source_url=url,
                    source_domain=res["domain"],
                    source_type="scraped_web_lead",
                    title=f"Web Lead: {res['title']}",
                    snippet_or_excerpt=combined_snippet[:600],
                    raw_data={
                        "url": url,
                        "title": res["title"],
                        "domain": res["domain"],
                        "scraped_intelligence": scraped_data,
                    },
                    normalized_fields={
                        "url": url,
                        "domain": res["domain"],
                        "emails": scraped_data.get("emails", []),
                        "phones": scraped_data.get("phones", []),
                        "social_links": scraped_data.get("social_links", []),
                    },
                    confidence="medium" if extracted_notes else "low",
                    limitations=[_DISCLAIMER],
                )
                evidence_items.append(ev_data)

        # Cache result
        set_osint_cached_response(
            cache_key,
            self.metadata.name,
            {"evidence_items": [item.model_dump() for item in evidence_items]},
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status="success",
            input_type=tool_input.input_type,
            input_value=raw_val,
            evidence_items=evidence_items,
            disclaimer=_DISCLAIMER,
        )

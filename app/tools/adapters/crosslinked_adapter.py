"""
CrossLinked LinkedIn Employee Enumeration Adapter.

Scrapes LinkedIn employee profiles from any company using Google/Bing search
dorks — NO LinkedIn login, NO API key, NO ban risk.

How it works:
  Bing dork: "Company Name" site:linkedin.com/in
  Google dork: site:linkedin.com/in "Company Name"

Returns structured list of employees: name, job title, LinkedIn profile URL.
High-value for corporate OSINT:
- Identifying who works at a target company
- Building org charts from public data
- Correlating domains → companies → employees → email permutations

SAFETY & POLICY COMPLIANCE:
- 100% passive search engine scraping of publicly indexed LinkedIn profiles.
- Zero LinkedIn authentication — never touches LinkedIn servers directly.
- Read-only public profile URL extraction from Google/Bing search results only.
- A listed employee is an investigative lead, NOT confirmation of current employment.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from typing import Any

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
    "Employee data sourced from publicly indexed LinkedIn profiles via search engine dorks. "
    "No LinkedIn authentication, API, or private data was accessed. "
    "Listed individuals are from public search index results only. "
    "Employment status and details may be outdated. "
    "This is an investigative lead — NOT verified current employment data."
)

_PRIVACY_NOTES = (
    "Queries Bing/Google public search index for LinkedIn profile URLs matching the target company. "
    "No request is made directly to LinkedIn. Search engine result pages are parsed for name and title. "
    "No account, session, or credential is involved."
)

_MAX_EMPLOYEES = 20  # Cap results to avoid overwhelming the UI


def _run_crosslinked_sync(company_name: str, search_engine: str = "bing") -> list[dict[str, str]]:
    """Synchronous CrossLinked search with DDGS LinkedIn fallback."""
    out: list[dict[str, str]] = []
    seen_names: set[str] = set()

    try:
        import contextlib
        import io
        from crosslinked import CrossLinked  # type: ignore[import]

        cl = CrossLinked(
            search_engine=search_engine,
            target=company_name,
            timeout=6,
            conn_timeout=4,
            jitter=0,
        )
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            raw_results: list[Any] = cl.search()

        for r in raw_results:
            if len(out) >= _MAX_EMPLOYEES:
                break
            if not isinstance(r, dict):
                continue

            name = (r.get("name") or "").strip()
            url = (r.get("url") or "").strip()
            title = (r.get("title") or "").strip()

            if not name or not url:
                continue

            norm_name = name.lower()
            if norm_name in seen_names:
                continue
            seen_names.add(norm_name)

            out.append({"name": name, "title": title, "url": url})
    except Exception as exc:
        logger.debug("[crosslinked] Bing scrape notice: %s", exc)

    # Reliable DDGS LinkedIn Fallback whenever CrossLinked Bing scraper is throttled/empty
    if not out:
        try:
            from ddgs import DDGS
            with DDGS() as ddgs:
                for res in ddgs.text(f'site:linkedin.com/in "{company_name}"', max_results=12):
                    href = res.get("href") or ""
                    title_raw = res.get("title") or ""
                    if "linkedin.com/in/" not in href:
                        continue
                    # Typical LinkedIn title: "First Last - Title - Company | LinkedIn"
                    parts = [p.strip() for p in title_raw.replace("| LinkedIn", "").split(" - ") if p.strip()]
                    name = parts[0] if parts else title_raw.split("|")[0].strip()
                    role = " - ".join(parts[1:]) if len(parts) > 1 else (res.get("body") or "")[:90]
                    if not name or name.lower() in seen_names:
                        continue
                    seen_names.add(name.lower())
                    out.append({"name": name, "title": role, "url": href})
                    if len(out) >= _MAX_EMPLOYEES:
                        break
        except Exception as exc:
            logger.debug("[crosslinked] DDGS LinkedIn fallback notice: %s", exc)

    return out


def _extract_company_from_input(val: str) -> str:
    """Extract a usable company search name from domain or direct company input."""
    val = val.strip()
    # If it looks like a domain (has dot, no spaces), strip TLD for better search
    if "." in val and " " not in val:
        base = val.split(".")[0]
        return base.capitalize()
    return val


class CrossLinkedAdapter(OSINTToolProvider):
    """
    Adapter executing CrossLinked for LinkedIn employee enumeration via search dorks.

    Accepts a domain or company name and returns a list of publicly indexed
    LinkedIn profiles of employees — zero authentication required.
    """

    metadata = OSINTToolMetadata(
        name="crosslinked",
        display_name="CrossLinked LinkedIn Employee Enumerator",
        description=(
            "Discovers LinkedIn employees of a target company via Google/Bing dorks. "
            "No LinkedIn login required. Returns names, job titles, and profile URLs "
            "from publicly indexed profiles. Zero ban risk."
        ),
        supported_inputs=["domain", "company", "note"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=5,
        default_cache_ttl=86400,
        terms_url="https://github.com/m8sec/crosslinked",
        privacy_notes=_PRIVACY_NOTES,
        limitations_disclaimer=_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        try:
            from crosslinked import CrossLinked  # noqa: F401
            return True
        except ImportError:
            return False

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="blocked",
                input_type=tool_input.input_type,
                input_value=tool_input.value,
                error_message="Blocked: user confirmation required before LinkedIn enumeration.",
                disclaimer=_DISCLAIMER,
            )

        company_name = _extract_company_from_input(tool_input.value)
        if not company_name or len(company_name) < 2:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=tool_input.value,
                error_message="Invalid company name or domain provided.",
                disclaimer=_DISCLAIMER,
            )

        # Cache check
        cache_key = f"crosslinked:{hashlib.sha256(company_name.lower().encode()).hexdigest()[:16]}"
        cached = get_osint_cached_response(cache_key, self.metadata.default_cache_ttl)
        if cached and "evidence_items" in cached:
            logger.info("[crosslinked] Cache HIT for company=%s", company_name)
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="success",
                input_type=tool_input.input_type,
                input_value=company_name,
                cached=True,
                evidence_items=[OSINTEvidenceData(**item) for item in cached["evidence_items"]],
                disclaimer=_DISCLAIMER,
            )

        log_osint_usage(self.metadata.name)

        # Run in thread pool (CrossLinked is synchronous and uses requests)
        loop = asyncio.get_event_loop()
        try:
            employees = await asyncio.wait_for(
                loop.run_in_executor(None, _run_crosslinked_sync, company_name, "bing"),
                timeout=20.0,
            )
        except asyncio.TimeoutError:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="timeout",
                input_type=tool_input.input_type,
                input_value=company_name,
                error_message=f"CrossLinked timed out searching for employees of '{company_name}'.",
                disclaimer=_DISCLAIMER,
            )
        except Exception as exc:
            logger.warning("[crosslinked] Unexpected error for %s: %s", company_name, exc)
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type=tool_input.input_type,
                input_value=company_name,
                error_message=f"CrossLinked search failed: {exc}",
                disclaimer=_DISCLAIMER,
            )

        if not employees:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="partial",
                input_type=tool_input.input_type,
                input_value=company_name,
                error_message=(
                    f"No LinkedIn employee profiles found for '{company_name}' via public search. "
                    "Try alternate company name spellings or the full legal entity name."
                ),
                disclaimer=_DISCLAIMER,
            )

        # Build evidence items
        evidence_items: list[OSINTEvidenceData] = []
        linkedin_company_url = (
            f"https://www.linkedin.com/company/{company_name.lower().replace(' ', '-')}/"
        )

        # One summary evidence item with all employees listed
        employee_lines = []
        for emp in employees:
            name = emp["name"]
            title = emp.get("title", "")
            url = emp["url"]
            line = f"• {name}"
            if title:
                line += f" — {title}"
            line += f" ({url})"
            employee_lines.append(line)

        full_list = "\n".join(employee_lines)
        chain_tips = (
            "Chain Tips: Use names to generate email permutations (firstname.lastname@domain.com). "
            "Search each name + company name in Google for more context. "
            "Job titles reveal org structure and key decision-makers."
        )

        evidence_items.append(
            OSINTEvidenceData(
                source_url=linkedin_company_url,
                source_domain="linkedin.com",
                source_type="corporate_osint",
                title=f"LinkedIn Employees of '{company_name}' — {len(employees)} Found",
                snippet_or_excerpt=(
                    f"{len(employees)} employee(s) publicly indexed for {company_name}. "
                    f"Top: {employees[0]['name']}"
                    + (f" ({employees[0]['title']})" if employees[0].get("title") else "")
                    + f". {chain_tips}"
                ),
                raw_data={"company": company_name, "employees": employees, "count": len(employees)},
                normalized_fields={
                    "company": company_name,
                    "employee_count": len(employees),
                    "top_employee": employees[0]["name"] if employees else "",
                    "employee_list": full_list,
                },
                confidence="medium",
                limitations=[
                    "Results from public search engine indexing only — not from LinkedIn directly.",
                    "Employment status may be outdated (profiles may not reflect current job).",
                    "Not all employees will appear — only those with publicly indexed profiles.",
                ],
            )
        )

        # Add top 5 individual employees as separate chain-ready evidence
        for emp in employees[:5]:
            evidence_items.append(
                OSINTEvidenceData(
                    source_url=emp["url"],
                    source_domain="linkedin.com",
                    source_type="corporate_osint",
                    title=f"LinkedIn: {emp['name']} at {company_name}",
                    snippet_or_excerpt=(
                        f"{emp['name']}"
                        + (f", {emp['title']}" if emp.get("title") else "")
                        + f" at {company_name}. Profile: {emp['url']}"
                    ),
                    raw_data=emp,
                    normalized_fields={
                        "name": emp["name"],
                        "title": emp.get("title", ""),
                        "company": company_name,
                        "linkedin_url": emp["url"],
                    },
                    confidence="medium",
                    limitations=["Profile may be outdated or user may have changed roles."],
                )
            )

        # Cache and return
        set_osint_cached_response(
            cache_key,
            self.metadata.name,
            {"evidence_items": [item.model_dump() for item in evidence_items]},
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            status="success",
            input_type=tool_input.input_type,
            input_value=company_name,
            evidence_items=evidence_items,
            disclaimer=_DISCLAIMER,
        )

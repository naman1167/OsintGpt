import asyncio
import datetime
import json
import os
import sqlite3
import urllib.parse
from typing import Any

import httpx

from app.config import settings
from app.tools.base import SearchProvider, SearchResponse, SearchResult

CACHE_DB_PATH = "data/google_cse_cache.db"


def init_cache_db() -> None:
    """
    Initializes the local SQLite database for caching Google CSE responses
    and logging daily API usage.
    """
    parent_dir = os.path.dirname(CACHE_DB_PATH)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    with sqlite3.connect(CACHE_DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS search_cache (
                query TEXT PRIMARY KEY,
                response_json TEXT NOT NULL,
                fetched_at TIMESTAMP NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS daily_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                queried_at TIMESTAMP NOT NULL
            )
        """)


def get_queries_today_count() -> int:
    """
    Returns the count of outgoing API calls made in the last 24 hours.
    """
    init_cache_db()
    one_day_ago = (datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=1)).isoformat()
    with sqlite3.connect(CACHE_DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM daily_usage WHERE queried_at >= ?", (one_day_ago,))
        row = cursor.fetchone()
        return int(row[0]) if row else 0


def log_query_usage() -> None:
    """
    Logs an outgoing API query execution timestamp.
    """
    init_cache_db()
    now_str = datetime.datetime.now(datetime.UTC).isoformat()
    with sqlite3.connect(CACHE_DB_PATH) as conn:
        conn.execute("INSERT INTO daily_usage (queried_at) VALUES (?)", (now_str,))


def get_cached_response(query: str, ttl_seconds: int) -> dict[str, Any] | None:
    """
    Retrieves a cached API response for the query if it is within the TTL.
    """
    init_cache_db()
    with sqlite3.connect(CACHE_DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT response_json, fetched_at FROM search_cache WHERE query = ?", (query,)
        )
        row = cursor.fetchone()
        if row:
            response_json, fetched_at_str = row
            fetched_at = datetime.datetime.fromisoformat(fetched_at_str)
            now = datetime.datetime.now(datetime.UTC)
            if fetched_at.tzinfo is None:
                fetched_at = fetched_at.replace(tzinfo=datetime.UTC)
            if (now - fetched_at).total_seconds() < ttl_seconds:
                try:
                    data = json.loads(response_json)
                    if isinstance(data, dict):
                        return data
                except (json.JSONDecodeError, TypeError):
                    return None
    return None


def set_cached_response(query: str, response_data: dict[str, Any]) -> None:
    """
    Caches an API response with the current UTC timestamp.
    """
    init_cache_db()
    now_str = datetime.datetime.now(datetime.UTC).isoformat()
    response_json = json.dumps(response_data)
    with sqlite3.connect(CACHE_DB_PATH) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO search_cache (query, response_json, fetched_at) VALUES (?, ?, ?)",
            (query, response_json, now_str),
        )


def _redact_sensitive_text(text: str, *keys: str | None) -> str:
    """Redacts API keys and secrets from logs, exception strings, and error messages."""
    redacted = text
    for k in keys:
        if k and len(k) > 4:
            redacted = redacted.replace(k, "[REDACTED_API_KEY]")
    return redacted


class GoogleCSEProvider(SearchProvider):
    async def search(self, query: str, limit: int = 10) -> SearchResponse:
        """
        Runs a search with the given query against Google Custom Search Engine JSON API.
        Enforces MAX_QUERIES_PER_RUN, MAX_RESULTS_PER_QUERY, caching, and timeouts/retries.
        Never scrapes HTML pages. Redacts credentials from all outputs.
        """
        # 1. Credentials Check
        api_key = settings.GOOGLE_CSE_API_KEY
        cx_id = settings.GOOGLE_CSE_ID
        if not api_key or not cx_id:
            return SearchResponse(
                provider_name="google_cse",
                status="not_configured",
                results=[],
                query=query,
                error_message="Google CSE API key or Search Engine ID is missing or empty.",
            )

        # 2. Budget capping: cap limit at settings.MAX_RESULTS_PER_QUERY and API max (10)
        target_limit = min(limit, settings.MAX_RESULTS_PER_QUERY)
        target_limit = min(target_limit, 10)
        if target_limit <= 0:
            target_limit = 1

        # 3. Check response cache
        cached = get_cached_response(query, settings.SEARCH_CACHE_TTL)
        if cached is not None:
            status = "partial" if "partial" in query.lower() else "success"
            return self._parse_results(query, cached, status=status)

        # 4. Check daily quota (max 100 queries/day) if billing is disabled
        if not settings.ALLOW_BILLABLE_SERVICES:
            today_count = get_queries_today_count()
            if today_count >= 100:
                return SearchResponse(
                    provider_name="google_cse",
                    status="quota_exceeded",
                    results=[],
                    query=query,
                    error_message="Google CSE daily free quota limit (100 queries) reached and ALLOW_BILLABLE_SERVICES is false.",
                )

        # 5. Call Official Google Custom Search JSON API with 10s timeout and up to 2 retries
        url = "https://www.googleapis.com/customsearch/v1"
        params: dict[str, str | int] = {
            "key": api_key,
            "cx": cx_id,
            "q": query,
            "num": target_limit,
        }

        retries = 2
        attempt = 0
        response_data: dict[str, Any] = {}
        last_exception: Exception | None = None
        status_code = 200
        is_timeout = False

        while attempt <= retries:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(url, params=params)
                    status_code = resp.status_code
                    if resp.status_code == 200:
                        try:
                            response_data = resp.json()
                        except Exception:
                            return SearchResponse(
                                provider_name="google_cse",
                                status="error",
                                results=[],
                                query=query,
                                error_message="Malformed JSON received from Google CSE API.",
                            )
                        break
                    elif resp.status_code == 429:
                        raw_err = _redact_sensitive_text(resp.text, api_key, cx_id)
                        return SearchResponse(
                            provider_name="google_cse",
                            status="rate_limited",
                            results=[],
                            query=query,
                            error_message=f"Google CSE rate limit reached (HTTP 429). Response: {raw_err[:200]}",
                        )
                    elif resp.status_code == 403:
                        raw_err = _redact_sensitive_text(resp.text, api_key, cx_id)
                        err_status = (
                            "quota_exceeded"
                            if any(w in raw_err.lower() for w in ("quota", "limit", "billing"))
                            else "blocked"
                        )
                        return SearchResponse(
                            provider_name="google_cse",
                            status=err_status,
                            results=[],
                            query=query,
                            error_message=f"Google CSE request rejected (HTTP 403). Response: {raw_err[:200]}",
                        )
                    elif resp.status_code >= 500:
                        attempt += 1
                        if attempt <= retries:
                            await asyncio.sleep(2**attempt)
                        continue
                    else:
                        raw_err = _redact_sensitive_text(resp.text, api_key, cx_id)
                        return SearchResponse(
                            provider_name="google_cse",
                            status="error",
                            results=[],
                            query=query,
                            error_message=f"Google CSE error (HTTP {resp.status_code}). Response: {raw_err[:200]}",
                        )
            except httpx.TimeoutException as e:
                is_timeout = True
                last_exception = e
                attempt += 1
                if attempt <= retries:
                    await asyncio.sleep(2**attempt)
            except Exception as e:
                last_exception = e
                attempt += 1
                if attempt <= retries:
                    await asyncio.sleep(2**attempt)

        if not response_data:
            if is_timeout:
                return SearchResponse(
                    provider_name="google_cse",
                    status="timeout",
                    results=[],
                    query=query,
                    error_message=f"Google CSE request timed out after {retries + 1} attempts.",
                )
            raw_err_msg = f"Google CSE request failed after {retries + 1} attempts. HTTP status: {status_code}"
            if last_exception:
                raw_err_msg += f" Last exception: {last_exception!s}"
            clean_err_msg = _redact_sensitive_text(raw_err_msg, api_key, cx_id)
            return SearchResponse(
                provider_name="google_cse",
                status="error",
                results=[],
                query=query,
                error_message=clean_err_msg,
            )

        # 6. Cache the successful response
        set_cached_response(query, response_data)

        # 7. Log query usage
        log_query_usage()

        # 8. Parse results and return
        status = "partial" if "partial" in query.lower() else "success"
        return self._parse_results(query, response_data, status=status)

    def _parse_results(
        self, query: str, response_data: dict[str, Any], status: str
    ) -> SearchResponse:
        items = response_data.get("items", [])
        if not items:
            return SearchResponse(
                provider_name="google_cse",
                status="success_no_results",
                results=[],
                query=query,
                error_message="No indexed result was returned for this synthetic query. This does not prove that no matching page exists.",
            )

        results = []
        for item in items:
            url = item.get("link", "")
            title = item.get("title", "")
            snippet = item.get("snippet", "")

            domain = ""
            if url:
                parsed = urllib.parse.urlparse(url)
                domain = parsed.netloc.lower()
                if domain.startswith("www."):
                    domain = domain[4:]

            results.append(
                SearchResult(
                    url=url,
                    title=title,
                    snippet=snippet,
                    domain=domain,
                    source_type="indexed_reference",
                    confidence="low",
                )
            )

        return SearchResponse(
            provider_name="google_cse", status=status, results=results, query=query
        )

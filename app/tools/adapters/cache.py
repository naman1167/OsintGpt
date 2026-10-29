import datetime
import json
import os
import sqlite3
from typing import Any

OSINT_CACHE_DB_PATH = "data/osint_cache.db"


def init_osint_cache_db() -> None:
    """
    Initializes local SQLite database for caching OSINT tool responses and query logs.
    """
    parent_dir = os.path.dirname(OSINT_CACHE_DB_PATH)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    with sqlite3.connect(OSINT_CACHE_DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS osint_cache (
                cache_key TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                response_json TEXT NOT NULL,
                fetched_at TIMESTAMP NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS osint_daily_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider TEXT NOT NULL,
                queried_at TIMESTAMP NOT NULL
            )
        """)


def get_osint_cached_response(cache_key: str, ttl_seconds: int) -> dict[str, Any] | None:
    """
    Retrieves a cached JSON response for the given cache key if not expired.
    """
    init_osint_cache_db()
    with sqlite3.connect(OSINT_CACHE_DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT response_json, fetched_at FROM osint_cache WHERE cache_key = ?", (cache_key,)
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


def set_osint_cached_response(cache_key: str, provider: str, response_data: dict[str, Any]) -> None:
    """
    Saves a JSON response to cache under the given key.
    """
    init_osint_cache_db()
    now_str = datetime.datetime.now(datetime.UTC).isoformat()
    response_json = json.dumps(response_data)
    with sqlite3.connect(OSINT_CACHE_DB_PATH) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO osint_cache (cache_key, provider, response_json, fetched_at) VALUES (?, ?, ?, ?)",
            (cache_key, provider, response_json, now_str),
        )


def log_osint_usage(provider: str) -> None:
    """
    Records an outgoing external request timestamp for quota tracking.
    """
    init_osint_cache_db()
    now_str = datetime.datetime.now(datetime.UTC).isoformat()
    with sqlite3.connect(OSINT_CACHE_DB_PATH) as conn:
        conn.execute(
            "INSERT INTO osint_daily_usage (provider, queried_at) VALUES (?, ?)",
            (provider, now_str),
        )


def get_osint_queries_today_count(provider: str) -> int:
    """
    Returns count of outgoing requests made to a specific provider in the last 24 hours.
    """
    init_osint_cache_db()
    one_day_ago = (datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=1)).isoformat()
    with sqlite3.connect(OSINT_CACHE_DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM osint_daily_usage WHERE provider = ? AND queried_at >= ?",
            (provider, one_day_ago),
        )
        row = cursor.fetchone()
        return int(row[0]) if row else 0

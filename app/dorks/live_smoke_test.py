"""
Controlled Live Google Custom Search Engine Smoke Test Runner.

Strict Safety Boundaries:
- Refuses to execute unless ENABLE_LIVE_SMOKE_TEST=true and LIVE_SMOKE_TEST_CONFIRMATION=I_APPROVE_ONE_SYNTHETIC_SEARCH.
- Only accepts synthetic username 'fraudtrace_dork_demo_2026'.
- Executes exactly one query with limit=3 and zero pagination.
- Zero search-page scraping (Official Google Custom Search JSON API only).
- Zero URL-following, zero image downloading, zero secondary pivots.
- Full provenance tracking linked to cipher387/Dorks-collections-list.
"""

from __future__ import annotations

import asyncio
import datetime
import logging
import sys
import uuid
from typing import Any

from app.config import settings
from app.dorks.dork_catalogue import get_dork_template_by_id
from app.dorks.dork_safety import check_sensitive_keywords, render_dork_template
from app.dorks.provenance import compute_sha256
from app.tools.base import SearchResponse
from app.tools.google_cse_provider import GoogleCSEProvider

logger = logging.getLogger(__name__)

# Mandatory synthetic target constants
SYNTHETIC_TARGET_USERNAME = "fraudtrace_dork_demo_2026"
MANDATORY_CONFIRMATION_STRING = "I_APPROVE_ONE_SYNTHETIC_SEARCH"
EXPECTED_DORK_ID = "DORK-98C27D23"
EXPECTED_TEMPLATE = 'site:instagram.com "{username}"'
PRIMARY_REPO_URL = "https://github.com/cipher387/Dorks-collections-list"
PRIMARY_REVISION = "c387d01"


class SmokeTestGateError(Exception):
    """Raised when safety confirmation gates fail."""


def verify_safety_gates(
    enable_smoke_test: bool | str | None,
    confirmation_string: str | None,
    target_username: str,
) -> None:
    """
    Validates that the live smoke test is explicitly authorized and targeted only at synthetic data.
    """
    is_enabled = False
    if isinstance(enable_smoke_test, bool):
        is_enabled = enable_smoke_test
    elif isinstance(enable_smoke_test, str):
        is_enabled = enable_smoke_test.strip().lower() in ("true", "1", "yes")

    if not is_enabled:
        raise SmokeTestGateError(
            "Live smoke test is DISABLED. Set ENABLE_LIVE_SMOKE_TEST=true in environment to enable."
        )

    if (confirmation_string or "").strip() != MANDATORY_CONFIRMATION_STRING:
        raise SmokeTestGateError(
            f"Missing or invalid confirmation token. "
            f"Expected LIVE_SMOKE_TEST_CONFIRMATION='{MANDATORY_CONFIRMATION_STRING}'."
        )

    if target_username.strip() != SYNTHETIC_TARGET_USERNAME:
        raise SmokeTestGateError(
            f"Forbidden target: '{target_username}'. "
            f"Live smoke test is strictly restricted to synthetic username '{SYNTHETIC_TARGET_USERNAME}'."
        )


async def run_controlled_live_smoke_test(
    provider: GoogleCSEProvider | None = None,
) -> dict[str, Any]:
    """
    Executes the controlled, single-request live Google CSE smoke test.
    Returns structured provenance and execution results.
    """
    # 1. Gate verification
    verify_safety_gates(
        enable_smoke_test=getattr(settings, "ENABLE_LIVE_SMOKE_TEST", False),
        confirmation_string=getattr(settings, "LIVE_SMOKE_TEST_CONFIRMATION", ""),
        target_username=SYNTHETIC_TARGET_USERNAME,
    )

    # 2. Template verification & provenance resolution
    tmpl = get_dork_template_by_id(EXPECTED_DORK_ID)
    dork_provenance = "confirmed" if tmpl else "unconfirmed"
    source_url = tmpl.source_url if tmpl else PRIMARY_REPO_URL
    source_revision = tmpl.source_revision if tmpl else PRIMARY_REVISION

    # 3. Render safe dork query
    substitutions = {"username": SYNTHETIC_TARGET_USERNAME}
    template_str = tmpl.template if tmpl else EXPECTED_TEMPLATE
    rendered_query, is_safe, err = render_dork_template(template_str, substitutions)

    if not is_safe or not rendered_query:
        raise SmokeTestGateError(f"Dork rendering failed safety validation: {err}")

    # Ensure rendered query contains zero blocked keywords
    violations = check_sensitive_keywords(rendered_query)
    if violations:
        raise SmokeTestGateError(
            f"Rendered query contains blocked security keywords: {', '.join(violations)}"
        )

    # 4. Execute exactly one query via GoogleCSEProvider (max 3 results)
    search_provider = provider or GoogleCSEProvider()
    search_res: SearchResponse = await search_provider.search(rendered_query, limit=3)

    # 5. Build evidence items with full cryptographic provenance
    retrieved_at = datetime.datetime.now(datetime.UTC).isoformat()
    content_hash = compute_sha256(rendered_query)

    evidence_items = []
    for item in search_res.results:
        ev_id = f"EVID-LIVE-{uuid.uuid4().hex[:8].upper()}"
        ev_record = {
            "evidence_id": ev_id,
            "dork_id": EXPECTED_DORK_ID,
            "source_repository": source_url.replace("https://github.com/", ""),
            "source_url": source_url,
            "source_revision": source_revision,
            "source_content_hash": content_hash,
            "rendered_query": rendered_query,
            "search_provider": search_res.provider_name,
            "retrieved_at": retrieved_at,
            "result_url": item.url,
            "title": item.title,
            "snippet": item.snippet,
            "source_domain": item.domain,
            "source_type": "indexed_reference",
            "confidence": "low",
            "disclaimer": (
                "This result is a public indexed reference to the synthetic test clue. "
                "It does not prove that the referenced account or page belongs to any real target."
            ),
        }
        evidence_items.append(ev_record)

    output: dict[str, Any] = {
        "status": search_res.status,
        "provider": search_res.provider_name,
        "query": rendered_query,
        "dork_id": EXPECTED_DORK_ID,
        "dork_provenance": dork_provenance,
        "source_repository": source_url,
        "source_revision": source_revision,
        "result_count": len(search_res.results),
        "evidence_items": evidence_items,
        "error_message": search_res.error_message,
        "executed_at": retrieved_at,
    }
    return output


def main() -> None:
    print("=" * 70)
    print("FraudTrace / OsintGpt — Controlled Live Google CSE Smoke Test")
    print("=" * 70)

    try:
        results = asyncio.run(run_controlled_live_smoke_test())
        print(f"\nStatus: {results['status']}")
        print(f"Provider: {results['provider']}")
        print(f"Query: {results['query']}")
        print(f"Dork ID: {results['dork_id']}")
        print(f"Dork Provenance: {results['dork_provenance']}")
        print(f"Source Repo: {results['source_repository']} (rev: {results['source_revision']})")
        print(f"Results Returned: {results['result_count']}")

        if results.get("error_message"):
            print(f"Provider Message: {results['error_message']}")

        if results["evidence_items"]:
            print("\nEvidence Ingested:")
            for ev in results["evidence_items"]:
                print(f"  - [{ev['evidence_id']}] {ev['title']} ({ev['result_url']})")
                print(f"    Snippet: {ev['snippet']}")
        elif results["status"] == "success_no_results":
            print(
                "\nResult: No indexed result was returned for this synthetic query. "
                "This does not prove that no matching page exists."
            )

        print("\nSmoke test execution completed cleanly.")
        sys.exit(0)

    except SmokeTestGateError as gate_err:
        print(f"\n[BLOCKED BY SAFETY GATE] {gate_err}\n")
        print("To safely run the single synthetic live smoke test:")
        print("  export ENABLE_LIVE_SMOKE_TEST=true")
        print(f"  export LIVE_SMOKE_TEST_CONFIRMATION={MANDATORY_CONFIRMATION_STRING}")
        print("  python -m app.dorks.live_smoke_test")
        sys.exit(1)
    except Exception as exc:
        print(f"\n[ERROR] Smoke test encountered unexpected error: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()

from app.tools.base import SearchProvider, SearchResponse, SearchResult

MOCK_FIXTURES: dict[str, list[dict[str, str]]] = {
    "scammer_bob_419": [
        {
            "url": "https://www.instagram.com/scammer_bob_419/",
            "title": "Bob (The Trader) (@scammer_bob_419) • Instagram photos and videos",
            "snippet": "Investments, quick cash, bitcoin helper. Direct Message for info. 500 followers, 20 posts.",
            "domain": "instagram.com",
        },
        {
            "url": "https://www.instagram.com/p/C_scammer_bob_post/",
            "title": "Bob on Instagram: 'Guaranteed returns! 100% real. DM for cashout'",
            "snippet": "Photo by Bob on Instagram on August 10, 2026. Image may contain: screen screenshot, text.",
            "domain": "instagram.com",
        },
    ],
    "alice_secure_fraud": [
        {
            "url": "https://www.instagram.com/alice_secure_fraud/",
            "title": "Alice | Cybersecurity Expert (@alice_secure_fraud) • Instagram",
            "snippet": "Defensive security researcher. I do not run investment schemes or sell cryptos. 1200 followers.",
            "domain": "instagram.com",
        }
    ],
    "synthetic_test_user": [
        {
            "url": "https://www.instagram.com/synthetic_test_user/",
            "title": "Synthetic Test Account (@synthetic_test_user) • Instagram",
            "snippet": "Official synthetic account for testing local OSINT agents. Built for development and unit testing.",
            "domain": "instagram.com",
        }
    ],
}


class MockProvider(SearchProvider):
    async def search(self, query: str, limit: int = 10) -> SearchResponse:
        """
        Mock search implementation returning deterministic local fixture results.
        Supports error, blocked, empty, and partial trigger words in the query.
        """
        query_lower = query.lower()

        # Handle explicit simulated states
        if "error" in query_lower:
            return SearchResponse(
                provider_name="mock",
                status="error",
                results=[],
                query=query,
                error_message="Simulated mock search engine error.",
            )

        if "blocked" in query_lower:
            return SearchResponse(
                provider_name="mock",
                status="blocked",
                results=[],
                query=query,
                error_message="Simulated network restriction or rate-limit blocking.",
            )

        if "empty" in query_lower:
            return SearchResponse(provider_name="mock", status="success", results=[], query=query)

        # Default results to return if no specific username matched
        results = []
        status = "mock"

        # Check if query contains any of our synthetic handles
        found_fixture = False
        for key, fixture_list in MOCK_FIXTURES.items():
            if key in query_lower:
                found_fixture = True
                for item in fixture_list[:limit]:
                    results.append(
                        SearchResult(
                            url=item["url"],
                            title=item["title"],
                            snippet=item["snippet"],
                            domain=item["domain"],
                            source_type="search_result",
                            confidence="low",  # Starts low per PRD requirements
                        )
                    )
                break

        # If a partial state is requested in query or we fall back
        if "partial" in query_lower and results:
            status = "partial"
            results = results[:1]

        # If nothing matches, return generic synthetic placeholder results
        if not found_fixture:
            results.append(
                SearchResult(
                    url="https://example.com/unverified-mock-result",
                    title="Example Mock Search Result",
                    snippet="This is a fallback mock search result containing no actual victim or real user data.",
                    domain="example.com",
                    source_type="search_result",
                    confidence="low",
                )
            )

        return SearchResponse(provider_name="mock", status=status, results=results, query=query)

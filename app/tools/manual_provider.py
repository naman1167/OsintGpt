import urllib.parse

from app.tools.base import SearchProvider, SearchResponse


class ManualProvider(SearchProvider):
    async def search(self, query: str, limit: int = 10) -> SearchResponse:
        """
        Since this is the manual provider, it does not fetch live results.
        It returns a 'not_configured' status to indicate manual action is needed.
        """
        return SearchResponse(
            provider_name="manual",
            status="not_configured",
            results=[],
            query=query,
            error_message=(
                "Manual mode is active. Live search APIs are not configured. "
                "Use the generated queries below to search manually in your browser."
            ),
        )


def generate_search_queries(username: str, display_name: str | None = None) -> list[str]:
    """
    Generates safe, controlled search queries according to templates.
    """
    clean_username = username.strip().replace(" ", "")
    queries = [
        f'site:instagram.com "{clean_username}"',
        f'site:instagram.com "@{clean_username}"',
        f'site:instagram.com inurl:/p/ "{clean_username}"',
        f'site:instagram.com inurl:/reel/ "{clean_username}"',
    ]
    if display_name:
        clean_display = display_name.strip()
        queries.append(f'site:instagram.com "{clean_display}"')
    return queries


def generate_google_search_link(query: str) -> str:
    """
    Creates a safe, URL-encoded Google search link.
    """
    encoded = urllib.parse.quote_plus(query)
    return f"https://www.google.com/search?q={encoded}"

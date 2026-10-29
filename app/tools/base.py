from typing import Protocol

from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    url: str = Field(..., description="The public URL of the result")
    title: str = Field(..., description="The title of the page/post")
    snippet: str = Field(..., description="Text snippet showing the context")
    domain: str = Field(..., description="The domain of the result (e.g. instagram.com)")
    source_type: str = Field(default="search_result", description="Type of source")
    confidence: str = Field(
        default="low", description="Initial confidence label: low, medium, high"
    )


class SearchResponse(BaseModel):
    provider_name: str = Field(..., description="Name of the search provider")
    status: str = Field(
        ..., description="Status: success, partial, blocked, error, not_configured, mock"
    )
    results: list[SearchResult] = Field(default_factory=list, description="List of search results")
    query: str = Field(..., description="The query that was executed")
    error_message: str | None = None


class SearchProvider(Protocol):
    async def search(self, query: str, limit: int = 10) -> SearchResponse:
        """
        Runs a search with the given query and returns a SearchResponse.
        """
        ...

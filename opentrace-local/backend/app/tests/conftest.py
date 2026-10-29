"""
OpenTrace Local — Pytest Configuration and Mock Fixtures.
Ensures 100% offline, mocked test execution.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any
from unittest.mock import MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


class InMemoryMongoCollection:
    """Mock MongoDB collection for testing without running Mongo daemon."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.docs: list[dict[str, Any]] = []

    async def insert_one(self, doc: dict[str, Any]) -> Any:
        self.docs.append(dict(doc))
        res = MagicMock()
        res.inserted_id = doc.get("_id")
        return res

    async def insert_many(self, docs: list[dict[str, Any]]) -> Any:
        for d in docs:
            self.docs.append(dict(d))
        res = MagicMock()
        res.inserted_ids = [d.get("_id") for d in docs]
        return res

    async def find_one(
        self, query: dict[str, Any], *args: Any, **kwargs: Any
    ) -> dict[str, Any] | None:
        for d in self.docs:
            match = True
            for k, v in query.items():
                if isinstance(v, dict) and "$ne" in v:
                    if d.get(k) == v["$ne"]:
                        match = False
                elif d.get(k) != v:
                    match = False
            if match:
                return dict(d)
        return None

    def find(self, query: dict[str, Any] | None = None, *args: Any, **kwargs: Any) -> Any:
        query = query or {}
        matched = []
        for d in self.docs:
            match = True
            for k, v in query.items():
                if isinstance(v, dict) and "$ne" in v:
                    if d.get(k) == v["$ne"]:
                        match = False
                elif d.get(k) != v:
                    match = False
            if match:
                matched.append(dict(d))

        class AsyncCursor:
            def __init__(self, items: list[dict[str, Any]]) -> None:
                self.items = items
                self._iter = iter(items)

            def sort(self, *args: Any, **kwargs: Any) -> AsyncCursor:
                return self

            def __aiter__(self) -> AsyncCursor:
                return self

            async def __anext__(self) -> dict[str, Any]:
                try:
                    return next(self._iter)
                except StopIteration:
                    raise StopAsyncIteration from None

        return AsyncCursor(matched)

    async def count_documents(self, query: dict[str, Any]) -> int:
        count = 0
        for d in self.docs:
            match = True
            for k, v in query.items():
                if d.get(k) != v:
                    match = False
            if match:
                count += 1
        return count

    async def find_one_and_update(
        self, query: dict[str, Any], update: dict[str, Any], *args: Any, **kwargs: Any
    ) -> dict[str, Any] | None:
        doc = await self.find_one(query)
        if doc and "$set" in update:
            doc.update(update["$set"])
            return doc
        return None

    async def delete_one(self, query: dict[str, Any]) -> Any:
        for i, d in enumerate(self.docs):
            match = True
            for k, v in query.items():
                if d.get(k) != v:
                    match = False
            if match:
                del self.docs[i]
                res = MagicMock()
                res.deleted_count = 1
                return res
        res = MagicMock()
        res.deleted_count = 0
        return res

    async def delete_many(self, query: dict[str, Any]) -> Any:
        deleted = 0
        self.docs = [d for d in self.docs if not all(d.get(k) == v for k, v in query.items())]
        res = MagicMock()
        res.deleted_count = deleted
        return res

    async def create_index(self, *args: Any, **kwargs: Any) -> str:
        return "mock_index"


class InMemoryMongoDB:
    def __init__(self) -> None:
        self.investigations = InMemoryMongoCollection("investigations")
        self.indicators = InMemoryMongoCollection("indicators")
        self.provider_runs = InMemoryMongoCollection("provider_runs")
        self.findings = InMemoryMongoCollection("findings")
        self.relationships = InMemoryMongoCollection("relationships")
        self.evidence_files = InMemoryMongoCollection("evidence_files")
        self.audit_events = InMemoryMongoCollection("audit_events")
        self.provider_configurations = InMemoryMongoCollection("provider_configurations")


@pytest.fixture
def mock_db(monkeypatch: pytest.MonkeyPatch) -> InMemoryMongoDB:
    mem_db = InMemoryMongoDB()

    async def _get_db() -> InMemoryMongoDB:
        return mem_db

    monkeypatch.setattr("app.db.get_db", _get_db)
    monkeypatch.setattr("app.api.investigations.get_db", _get_db)
    monkeypatch.setattr("app.api.indicators.get_db", _get_db)
    monkeypatch.setattr("app.api.scans.get_db", _get_db)
    monkeypatch.setattr("app.api.evidence.get_db", _get_db)
    monkeypatch.setattr("app.api.reports.get_db", _get_db)
    return mem_db


@pytest.fixture
async def client(mock_db: InMemoryMongoDB) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as c:
        yield c

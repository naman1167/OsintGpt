"""
OpenTrace Local — MongoDB Async Database Connection & Index Initialization.

Uses Motor for asynchronous operations with TTL auto-deletion for temporary data.
"""

from __future__ import annotations

import logging
from typing import Any

import pymongo
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config import settings

logger = logging.getLogger(__name__)

_mongo_client: AsyncIOMotorClient[Any] | None = None
_db: AsyncIOMotorDatabase[Any] | None = None


async def get_db() -> AsyncIOMotorDatabase[Any]:
    """Returns the connected AsyncIOMotorDatabase instance."""
    global _mongo_client, _db
    if _db is None:
        _mongo_client = AsyncIOMotorClient(
            settings.MONGODB_URI,
            serverSelectionTimeoutMS=settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
            connectTimeoutMS=settings.MONGODB_CONNECT_TIMEOUT_MS,
        )
        _db = _mongo_client[settings.MONGODB_DATABASE]
    return _db


async def close_db() -> None:
    """Closes the MongoDB connection pool."""
    global _mongo_client, _db
    if _mongo_client is not None:
        _mongo_client.close()
        _mongo_client = None
        _db = None
        logger.info("Closed MongoDB connection pool.")


async def init_indexes() -> None:
    """Creates collection indexes and TTL retention index for automated cleanup."""
    try:
        db = await get_db()

        # Investigations
        await db.investigations.create_index("created_at")
        await db.investigations.create_index("status")

        # Indicators
        await db.indicators.create_index(
            [("investigation_id", pymongo.ASCENDING), ("value_hash", pymongo.ASCENDING)]
        )
        await db.indicators.create_index("type")

        # Provider Runs
        await db.provider_runs.create_index("investigation_id")
        await db.provider_runs.create_index("provider")
        await db.provider_runs.create_index("started_at")

        # Findings
        await db.findings.create_index("investigation_id")
        await db.findings.create_index("indicator_id")
        await db.findings.create_index("input_hash")
        await db.findings.create_index("provider")
        await db.findings.create_index("confidence_label")

        # Relationships
        await db.relationships.create_index("investigation_id")
        await db.relationships.create_index(
            [("source_node", pymongo.ASCENDING), ("target_node", pymongo.ASCENDING)]
        )

        # Evidence Files & TTL Retention Index
        await db.evidence_files.create_index("investigation_id")
        await db.evidence_files.create_index("sha256")
        await db.evidence_files.create_index("expires_at", expireAfterSeconds=0)

        # Audit Events
        await db.audit_events.create_index("investigation_id")
        await db.audit_events.create_index("timestamp")

        # Provider Configurations
        await db.provider_configurations.create_index("provider_id", unique=True)

        # Pending Verification Challenges
        await db.challenges.create_index("investigation_id")
        await db.challenges.create_index("status")
        await db.challenges.create_index("created_at")

        logger.info("MongoDB indexes and TTL retention policies initialized successfully.")
    except Exception as exc:
        logger.warning(
            "Could not initialize MongoDB indexes (MongoDB may be offline for testing): %s",
            exc,
        )

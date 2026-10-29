"""
Dork Catalogue — central in-memory catalog and query interface for approved dork templates.
"""

from __future__ import annotations

from app.dorks.models import DorkCategory, DorkSource, DorkTemplate
from app.dorks.repository_ingester import RepositoryIngester

_GLOBAL_INGESTER: RepositoryIngester | None = None


def get_dork_ingester() -> RepositoryIngester:
    """Returns the singleton RepositoryIngester instance."""
    global _GLOBAL_INGESTER
    if _GLOBAL_INGESTER is None:
        _GLOBAL_INGESTER = RepositoryIngester()
    return _GLOBAL_INGESTER


def get_all_catalogued_sources() -> list[DorkSource]:
    """Returns all catalogued dork repositories, files, and reference documentation."""
    return get_dork_ingester().get_all_sources()


def get_all_dork_templates() -> list[DorkTemplate]:
    """Returns all parsed dork templates (both enabled safe and blocked)."""
    return get_dork_ingester().get_all_templates()


def get_safe_dork_templates(
    category: DorkCategory | None = None,
    target_type: str | None = None,
) -> list[DorkTemplate]:
    """
    Returns only verified, safe, and enabled dork templates.
    Never returns blocked or exploitative templates.
    """
    safe = get_dork_ingester().get_enabled_safe_templates()

    if category is not None:
        safe = [t for t in safe if t.category == category]

    if target_type is not None:
        safe = [t for t in safe if target_type in t.allowed_target_types]

    return safe


def get_blocked_dork_templates() -> list[DorkTemplate]:
    """Returns all blocked, catalogue-only, and sensitive templates for security auditing."""
    return get_dork_ingester().get_blocked_templates()


def get_dork_template_by_id(dork_id: str) -> DorkTemplate | None:
    """Retrieves a specific dork template by its deterministic dork_id."""
    for t in get_all_dork_templates():
        if t.dork_id == dork_id:
            return t
    return None

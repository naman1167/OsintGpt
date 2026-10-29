"""
Unit tests for Platform Taxonomy, Selector Classification, and Normalization.
"""

import pytest

from app.core.platform_taxonomy import (
    PLATFORM_CATEGORIES,
    PLATFORMS_TAXONOMY,
    classify_selector,
    get_platform,
    get_platforms_by_category,
    normalize_selector,
)
from app.schemas import PlatformCategory


def test_classify_selector_email():
    assert classify_selector("target@gmail.com") == "email"
    assert classify_selector("john.doe+osint@sub.domain.co.uk") == "email"


def test_classify_selector_phone():
    assert classify_selector("+1-555-123-4567") == "phone"
    assert classify_selector("+919876543210") == "phone"
    assert classify_selector("9876543210") == "phone"


def test_classify_selector_username():
    assert classify_selector("mrbeast") == "username"
    assert classify_selector("@nasa") == "username"
    assert classify_selector("cyber_sec_expert") == "username"


def test_normalize_selector():
    assert normalize_selector("  Target@Example.COM  ", "email") == "target@example.com"
    assert normalize_selector("  @nasa  ", "username") == "nasa"
    assert normalize_selector("+1 (555) 123-4567", "phone") == "+15551234567"


def test_taxonomy_categories_structure():
    assert len(PLATFORM_CATEGORIES) == 12
    for cat_name, meta in PLATFORM_CATEGORIES.items():
        assert "label" in meta
        assert "accent" in meta
        assert meta["accent"].startswith("#")


def test_platforms_taxonomy_count_and_lookup():
    assert len(PLATFORMS_TAXONOMY) >= 40
    github = get_platform("github")
    assert github is not None
    assert github["label"] == "GitHub"
    assert github["category"] == PlatformCategory.TECH_DEV.value

    gaming_platforms = get_platforms_by_category(PlatformCategory.GAMING.value)
    assert len(gaming_platforms) > 0
    slugs = [p["id"] for p in gaming_platforms]
    assert "minecraft" in slugs
